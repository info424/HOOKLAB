"use client";
import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from "react";
import type { Track } from "@/lib/types";

const COLORS = ["rgba(255,230,0,.40)", "rgba(124,196,255,.35)", "rgba(110,231,168,.35)"];
const DOT = ["bg-hi", "bg-[#7cc4ff]", "bg-[#6ee7a8]"];

type Region = { play: (stopAtEnd?: boolean) => void };
export type HookWaveformHandle = { playHook: (index: number) => void; stop: () => void };

type Props = { track: Track; onGenerate: () => void; busy: boolean; compact: boolean };

const HookWaveform = forwardRef<HookWaveformHandle, Props>(function HookWaveform(
  { track, onGenerate, busy, compact }, ref) {
  const box = useRef<HTMLDivElement>(null);
  const wsRef = useRef<{ pause: () => void; play: (s?: number, e?: number) => Promise<void> } | null>(null);
  const regionsRef = useRef<Map<string, Region>>(new Map());
  const [active, setActive] = useState<string | null>(null);
  const [waveOk, setWaveOk] = useState(true);

  useEffect(() => {
    let cancelled = false;          // StrictMode / fast re-render: never create a second waveform
    let ws: { destroy: () => void } | null = null;
    const regionsMap = regionsRef.current;
    regionsMap.clear();
    (async () => {
      try {
        const WaveSurfer = (await import("wavesurfer.js")).default;
        const Regions = (await import("wavesurfer.js/dist/plugins/regions.esm.js")).default;
        if (cancelled || !box.current) return;
        const inst = WaveSurfer.create({
          container: box.current, url: track.audio_url,
          peaks: [track.waveform], duration: track.duration_sec,   // no decoding: instant
          height: "auto", normalize: true,
          barWidth: 3, barGap: 2, barRadius: 2,
          waveColor: "#6b6b66", progressColor: "#ffffff", cursorColor: "#ffe600", cursorWidth: 2,
        });
        ws = inst; wsRef.current = inst;
        inst.on("finish", () => setActive(null));
        const regions = inst.registerPlugin(Regions.create());
        // Regions need the duration first, otherwise they all collapse at 0:00.
        inst.once("decode", () => {
          if (cancelled) return;
          track.hooks.forEach((h, i) => {
            const r = regions.addRegion({ start: h.start_sec, end: h.end_sec, color: COLORS[i % 3],
                                          drag: false, resize: false, content: `Hook ${i + 1}` });
            regionsMap.set(h.hook_id, r);
          });
        });
      } catch {
        if (!cancelled) setWaveOk(false);   // hook buttons still work without the waveform
      }
    })();
    return () => { cancelled = true; ws?.destroy(); wsRef.current = null; regionsMap.clear(); };
  }, [track]);

  // Fallback audio element if the waveform failed to load (cut #3 on Andrei's list).
  const audio = useRef<HTMLAudioElement>(null);
  const play = (id: string) => {
    const h = track.hooks.find((x) => x.hook_id === id);
    if (!h) return;
    if (active === id) { stop(); return; }
    setActive(id);
    const r = regionsRef.current.get(id);
    if (r) { r.play(true); return; }
    const a = audio.current;
    if (!a) return;
    a.currentTime = h.start_sec;
    a.play().catch(() => {});
    const stopAt = () => { if (a.currentTime >= h.end_sec) { a.pause(); a.removeEventListener("timeupdate", stopAt); setActive(null); } };
    a.addEventListener("timeupdate", stopAt);
  };
  const stop = () => { wsRef.current?.pause(); audio.current?.pause(); setActive(null); };

  useImperativeHandle(ref, () => ({
    playHook: (i: number) => { const h = track.hooks[i]; if (h) play(h.hook_id); },
    stop,
  }));

  return (
    <section className={compact ? "mb-6" : "mb-8 pop-in"}>
      <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1 mb-3">
        <h2 className="font-display text-[clamp(1.5rem,2.6vw,2.6rem)] font-bold">{track.title}</h2>
        <span className="text-lg text-mute">{track.bpm} BPM · {fmt(track.duration_sec)}</span>
      </div>

      {waveOk ? (
        <div ref={box} className="h-[16dvh] min-h-24 rounded-xl bg-panel p-2" />
      ) : (
        <audio ref={audio} src={track.audio_url} preload="auto" />
      )}

      <div className="mt-4 grid grid-cols-1 sm:grid-cols-3 gap-3 sm:gap-4">
        {track.hooks.map((h, i) => (
          <button key={h.hook_id} onClick={() => play(h.hook_id)} aria-pressed={active === h.hook_id}
            className={`rounded-xl p-4 text-left transition-colors
              ${active === h.hook_id ? "bg-hi text-black" : "bg-panel hover:bg-[#222]"}`}>
            <span className="flex items-center justify-between">
              <span className="font-display text-[clamp(2rem,3.2vw,3.4rem)] font-bold leading-none">{h.score}</span>
              <span className="flex items-center gap-2 text-lg">
                {active === h.hook_id ? "■ Stop" : "▶ Ascultă"} <kbd>{i + 1}</kbd>
              </span>
            </span>
            <span className="mt-2 flex items-center gap-2 text-xl font-semibold">
              <span className={`inline-block size-3 rounded-full ${active === h.hook_id ? "bg-black" : DOT[i % 3]}`} />
              Hook {i + 1} · {h.label} · {fmt(h.start_sec)}
            </span>
            {!compact && <span className={`block text-lg mt-1 ${active === h.hook_id ? "opacity-80" : "text-mute"}`}>{h.reason}</span>}
          </button>
        ))}
      </div>

      {!compact && (
        <button onClick={onGenerate} disabled={busy}
          className="mt-6 w-full sm:w-auto rounded-xl bg-hi px-8 py-4 text-2xl font-bold text-black hover:brightness-110 disabled:opacity-50">
          {busy ? "Pornesc…" : "Generează 9 variante"} <kbd className="ml-2 border-black/40">G</kbd>
        </button>
      )}
    </section>
  );
});

function fmt(s: number) {
  const t = Math.round(s);                  // nearest second: 12.98 s shows as 0:13, 59.6 s as 1:00
  const m = Math.floor(t / 60), r = t % 60;
  return `${m}:${String(r).padStart(2, "0")}`;
}

export default HookWaveform;
