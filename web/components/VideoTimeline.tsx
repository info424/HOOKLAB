"use client";
// v2: the artist's video on a timeline (filmstrip + activity curve) with 3 draggable, resizable segments.
// Custom pointer-events regions rather than the wavesurfer Regions plugin: we need hard 5–15 s limits enforced
// while dragging, big touch handles, labels that change with the score and no audio element; plain divs with
// pointer capture do all of that in a few lines, with no wavesurfer instance to create or destroy.
import { useRef, useState, type PointerEvent as RPointerEvent } from "react";
import type { Track, TrackVideo, VideoSegment } from "@/lib/types";
import * as api from "@/lib/api";
import VideoUpload from "./VideoUpload";
import { CropPreview, isLandscape, ratioLabel, useFrameAspect } from "./CropPreview";

const MIN = 5, MAX = 15, STEP = 0.5;
// Clearly different from the hook colours in HookWaveform (yellow, light blue, green).
const SEG = [
  { fill: "rgba(255,95,170,.28)", edge: "#ff5faa", dot: "bg-[#ff5faa]" },   // v1 pink
  { fill: "rgba(176,140,255,.28)", edge: "#b08cff", dot: "bg-[#b08cff]" },  // v2 violet
  { fill: "rgba(255,140,60,.28)", edge: "#ff8c3c", dot: "bg-[#ff8c3c]" },   // v3 orange
];
const PARTS = [
  ["motion", "Mișcare", 35], ["change", "Schimbări de cadru", 25],
  ["quality", "Claritate", 20], ["opening", "Început", 20],
] as const;

type Mode = "move" | "start" | "end";
type Props = { track: Track; onTrack: (t: Track) => void; compact: boolean };

export default function VideoTimeline({ track, onTrack, compact }: Props) {
  // Collapsed to one line by default on the hooks screen, so "Generează 9 variante" stays above the fold at
  // 1280x720 and the rehearsed 6-click demo is unchanged. The user opens it when they want the video part.
  const [open, setOpen] = useState(false);
  const aspect = useFrameAspect(track.video?.filmstrip_url, track.video?.filmstrip_frames);
  const wide = isLandscape(aspect) ? aspect : null;   // only landscape sources get the crop notes
  if (!track.video && compact) return null;
  if (!compact && !open) {
    const v = track.video;
    return (
      <button type="button" onClick={() => setOpen(true)} aria-expanded={false}
        className="mb-4 flex w-full items-center justify-between gap-4 rounded-xl bg-panel px-4 py-3 text-left text-lg hover:bg-white/10">
        <span>
          <span className="font-semibold">{v ? "Video-ul tău · 3 momente alese" : "Adaugă video-ul tău (opțional)"}</span>
          {v && <span className="ml-3 text-mute">{v.segments.map((s) => `${s.segment_id} ${s.score}`).join(" · ")}</span>}
          {v && wide && <span className="ml-3 whitespace-nowrap rounded-md border border-line px-2">{ratioLabel(wide)} → 9:16</span>}
        </span>
        <span className="shrink-0 text-mute">Deschide ▾</span>
      </button>
    );
  }
  if (!track.video) return <VideoUpload trackId={track.track_id} onTrack={onTrack} />;
  return <Timeline trackId={track.track_id} video={track.video} compact={compact} wide={wide} />;
}

const r2 = (x: number) => Math.round(x * 100) / 100;
const clamp = (x: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, x));

// Keeps a segment 5–15 s long and inside [0, duration]. Snaps the moved edge to 0.1 s.
function fit(mode: Mode, s0: number, e0: number, delta: number, dur: number): [number, number] {
  const snap = (x: number) => Math.round(x * 10) / 10;
  if (mode === "move") {
    const len = e0 - s0;
    const s = clamp(snap(s0 + delta), 0, Math.max(0, dur - len));
    return [r2(s), r2(Math.min(dur, s + len))];
  }
  if (mode === "start") return [r2(clamp(snap(s0 + delta), Math.max(0, e0 - MAX), e0 - MIN)), e0];
  return [s0, r2(clamp(snap(e0 + delta), s0 + MIN, Math.min(dur, s0 + MAX)))];
}

function Timeline({ trackId, video, compact, wide }: { trackId: string; video: TrackVideo; compact: boolean; wide: number | null }) {
  const dur = video.duration_sec;
  const [segs, setSegs] = useState<VideoSegment[]>(video.segments);
  const [src, setSrc] = useState(video);
  if (src !== video) { setSrc(video); setSegs(video.segments); }   // new upload: start from the server's picks
  const [pending, setPending] = useState<Record<string, boolean>>({});
  const [errors, setErrors] = useState<Record<string, string | null>>({});
  const reqs = useRef<Record<string, number>>({});   // latest request per segment; older answers are ignored
  const box = useRef<HTMLDivElement>(null);
  const drag = useRef<{ id: string; mode: Mode; x0: number; s0: number; e0: number; s: number; e: number } | null>(null);
  const [dragging, setDragging] = useState<string | null>(null);
  // Not draggable on the results screen (compact): moving a segment there would not change the clips.
  const editable = dur >= MIN && !compact;
  const [active, setActive] = useState<string | null>(null);   // last touched segment stays on top

  const place = (id: string, s: number, e: number) =>
    setSegs((prev) => prev.map((p) => (p.segment_id === id ? { ...p, start_sec: s, end_sec: e } : p)));

  async function commit(id: string, start: number, end: number) {
    const n = (reqs.current[id] ?? 0) + 1;
    reqs.current[id] = n;
    setPending((p) => ({ ...p, [id]: true }));
    setErrors((p) => ({ ...p, [id]: null }));
    try {
      const t = await api.setSegments(trackId, [{ segment_id: id, start_sec: start, end_sec: end }]);
      if (reqs.current[id] !== n) return;
      const fresh = t.video?.segments.find((x) => x.segment_id === id);
      // Identity by segment_id, order untouched: v1 stays first and paired with h1.
      if (fresh) setSegs((prev) => prev.map((p) => (p.segment_id === id ? fresh : p)));
    } catch (e) {
      if (reqs.current[id] === n) setErrors((p) => ({ ...p, [id]: (e as Error).message }));
    } finally {
      if (reqs.current[id] === n) setPending((p) => ({ ...p, [id]: false }));
    }
  }

  const down = (e: RPointerEvent<HTMLElement>, seg: VideoSegment, mode: Mode) => {
    if (!editable || e.button !== 0) return;
    e.preventDefault(); e.stopPropagation();
    e.currentTarget.setPointerCapture(e.pointerId);
    drag.current = { id: seg.segment_id, mode, x0: e.clientX, s0: seg.start_sec, e0: seg.end_sec, s: seg.start_sec, e: seg.end_sec };
    setDragging(seg.segment_id); setActive(seg.segment_id);
  };
  const move = (e: RPointerEvent<HTMLElement>) => {
    const d = drag.current, w = box.current?.getBoundingClientRect().width;
    if (!d || !w) return;
    const [s, en] = fit(d.mode, d.s0, d.e0, ((e.clientX - d.x0) / w) * dur, dur);
    if (s === d.s && en === d.e) return;
    d.s = s; d.e = en;
    place(d.id, s, en);
  };
  const up = () => {
    const d = drag.current;
    drag.current = null; setDragging(null);
    if (d && (d.s !== d.s0 || d.e !== d.e0)) commit(d.id, d.s, d.e);
  };

  // Steppers: the touch / keyboard fallback for dragging.
  const step = (seg: VideoSegment, mode: "move" | "end", delta: number) => {
    const [s, e] = fit(mode, seg.start_sec, seg.end_sec, delta, dur);
    if (s === seg.start_sec && e === seg.end_sec) return;
    place(seg.segment_id, s, e);
    commit(seg.segment_id, s, e);
  };

  const pct = (t: number) => `${(t / dur) * 100}%`;
  const n = Math.max(1, video.filmstrip_frames);
  const area = `M0,100 ${video.activity.map((a, i) => `L${(i / Math.max(1, video.activity.length - 1)) * 400},${100 - clamp(a, 0, 1) * 92}`).join(" ")} L400,100 Z`;

  return (
    <section className={compact ? "mb-6" : "mb-6 pop-in"}>
      <div className="mb-2 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <h3 className="text-xl font-semibold">Video-ul tău · 3 momente alese</h3>
        {!compact && editable && <span className="text-lg text-mute">Trage o zonă sau marginile ei (5–15 s)</span>}
      </div>
      {wide && (
        <p className="mb-2 text-lg">
          Video orizontal {ratioLabel(wide)} → clipurile se decupează vertical 9:16, pe centru
        </p>
      )}

      <div ref={box} className="relative h-[14dvh] min-h-28 select-none overflow-hidden rounded-xl bg-panel"
           style={{ touchAction: "none" }}>
        {/* Filmstrip: one tile per sprite frame */}
        <div className="absolute inset-0 flex opacity-50" aria-hidden>
          {Array.from({ length: n }, (_, i) => (
            <div key={i} className="h-full flex-1" style={{
              backgroundImage: `url(${video.filmstrip_url})`,
              backgroundSize: n > 1 ? `${n * 100}% 100%` : "cover",
              backgroundPosition: n > 1 ? `${(i / (n - 1)) * 100}% 0` : "center",
            }} />
          ))}
        </div>
        {/* Activity curve: 400 points, 0 = static, 1 = lots of motion */}
        <svg className="absolute inset-0 h-full w-full" viewBox="0 0 400 100" preserveAspectRatio="none" aria-hidden>
          <path d={area} fill="rgba(255,255,255,.22)" stroke="#fff" strokeWidth={1.5} vectorEffect="non-scaling-stroke" />
        </svg>

        {segs.map((s, i) => {
          const c = SEG[i % 3];
          return (
            <div key={s.segment_id}
              role="group" aria-label={`Segment ${s.segment_id}, ${fmt(s.start_sec)}–${fmt(s.end_sec)}, scor ${s.score}`}
              onPointerDown={(e) => down(e, s, "move")} onPointerMove={move} onPointerUp={up} onPointerCancel={up}
              className={`absolute inset-y-0 ${editable ? "cursor-grab active:cursor-grabbing" : ""} ${dragging === s.segment_id || active === s.segment_id ? "z-20" : "z-10"}`}
              style={{ left: pct(s.start_sec), width: pct(s.end_sec - s.start_sec), background: c.fill,
                       borderTop: `4px solid ${c.edge}`, borderBottom: `4px solid ${c.edge}` }}>
              <span className="pointer-events-none absolute left-1/2 top-1 -translate-x-1/2 whitespace-nowrap rounded-md bg-black/75 px-2 text-lg font-bold">
                {s.segment_id} · {s.score}{pending[s.segment_id] ? " …" : ""}
              </span>
            </div>
          );
        })}
        {/* Handles in a second layer above every segment body: segments overlap (the demo's do on purpose),
            so a handle inside a body could be covered by the next segment. */}
        {editable && segs.flatMap((s, i) => (["start", "end"] as const).map((m) => (
          <span key={`${s.segment_id}-${m}`} aria-hidden
            onPointerDown={(e) => down(e, s, m)} onPointerMove={move} onPointerUp={up} onPointerCancel={up}
            className="absolute inset-y-0 z-30 flex w-6 -translate-x-1/2 cursor-ew-resize items-center justify-center"
            style={{ left: pct(m === "start" ? s.start_sec : s.end_sec) }}>
            <span className="h-3/5 w-3 rounded-full border-2 border-black/60" style={{ background: SEG[i % 3].edge }} />
          </span>
        )))}
      </div>
      <div className="mt-1 flex justify-between text-lg text-mute"><span>0:00</span><span>{Math.floor(Math.round(dur) / 60)}:{String(Math.round(dur) % 60).padStart(2, "0")}</span></div>

      {!compact && (
        <>
          <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-3 sm:gap-4">
            {segs.map((s, i) => (
              <div key={s.segment_id} className="rounded-xl bg-panel p-4">
                <div className="flex items-center justify-between gap-3">
                  <span className="flex items-center gap-2 text-xl font-semibold">
                    <span className={`inline-block size-3 rounded-full ${SEG[i % 3].dot}`} />
                    {s.segment_id} · {s.label}
                  </span>
                  <span className="text-2xl font-bold">{s.score}<span className="text-lg text-mute">/100</span></span>
                </div>
                <p className="mt-1 text-lg">
                  {fmt(s.start_sec)}–{fmt(s.end_sec)} · {num(s.end_sec - s.start_sec)} s
                  {pending[s.segment_id] && (
                    <span className="ml-3 inline-block size-4 animate-spin rounded-full border-[3px] border-white border-t-transparent align-middle"
                          aria-label="Recalculez scorul" />
                  )}
                </p>
                <p className="mt-1 text-lg text-mute">{s.reason}</p>
                {wide && (
                  <CropPreview url={video.filmstrip_url} frames={video.filmstrip_frames} aspect={wide}
                    atSec={s.start_sec} durSec={dur} color={SEG[i % 3].edge} />
                )}
                <p className="mt-2 text-lg text-mute">
                  {PARTS.map(([k, label, max]) => `${label} ${s.breakdown[k]}/${max}`).join(" · ")}
                </p>
                {editable && (
                  <div className="mt-3 flex flex-wrap gap-x-4 gap-y-2 text-lg">
                    <Stepper label="Început" onMinus={() => step(s, "move", -STEP)} onPlus={() => step(s, "move", STEP)} />
                    <Stepper label="Durată" onMinus={() => step(s, "end", -STEP)} onPlus={() => step(s, "end", STEP)} />
                  </div>
                )}
                {errors[s.segment_id] && (
                  <p role="alert" className="mt-2 rounded-lg bg-red-700 px-3 py-1 text-lg">{errors[s.segment_id]}</p>
                )}
              </div>
            ))}
          </div>
          <p className="mt-3 text-lg">
            Perechi: <b>v1 merge cu h1, v2 cu h2, v3 cu h3.</b> Imaginea și sunetul se aleg independent: momentul din
            video nu trebuie să fie același cu momentul din piesă.
          </p>
          <p className="mt-1 text-lg text-mute">
            Scor euristic: mișcare 35, schimbări de cadru 25, claritate 20, început 20. Ponderile sunt stabilite de noi,
            nu învățate din date.
          </p>
        </>
      )}
    </section>
  );
}

function Stepper({ label, onMinus, onPlus }: { label: string; onMinus: () => void; onPlus: () => void }) {
  const btn = "min-w-[4.5rem] rounded-lg bg-line px-2 py-1 hover:bg-[#3a3a3a]";
  return (
    <span className="flex items-center gap-2">
      <span className="text-mute">{label}</span>
      <button className={btn} onClick={onMinus} aria-label={`${label} minus 0,5 secunde`}>−0,5</button>
      <button className={btn} onClick={onPlus} aria-label={`${label} plus 0,5 secunde`}>+0,5</button>
    </span>
  );
}

const num = (x: number) => x.toFixed(1).replace(".", ",");
function fmt(sec: number) {
  const s = Math.round(sec * 10) / 10;
  const m = Math.floor(s / 60), r = s - m * 60;
  return `${m}:${r < 10 ? "0" : ""}${num(r)}`;
}
