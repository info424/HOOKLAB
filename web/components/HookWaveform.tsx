"use client";
import { forwardRef, useEffect, useImperativeHandle, useLayoutEffect, useRef, useState } from "react";
import type { Track } from "@/lib/types";
import CountUp from "./CountUp";
import { EASE_IN, EXIT_MS, calm, springEase } from "@/lib/motion";

const COLORS = ["rgba(86,255,80,.32)", "rgba(108,182,255,.32)", "rgba(255,95,210,.32)"];
const DOT = ["bg-hi", "bg-[#6cb6ff]", "bg-[#ff5fd2]"];

type Region = { play: (stopAtEnd?: boolean) => void; element: HTMLElement | null };
export type HookWaveformHandle = { playHook: (index: number) => void; stop: () => void };

type Props = { track: Track; onGenerate: () => void; busy: boolean; compact: boolean; hasResults?: boolean };

const HookWaveform = forwardRef<HookWaveformHandle, Props>(function HookWaveform(
  { track, onGenerate, busy, compact, hasResults = false }, ref) {
  const box = useRef<HTMLDivElement>(null);
  const cards = useRef<HTMLDivElement>(null);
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
          waveColor: "#5c5c63", progressColor: "#ffffff", cursorColor: "#56ff50", cursorWidth: 2,
        });
        ws = inst; wsRef.current = inst;
        inst.on("finish", () => setActive(null));
        const regions = inst.registerPlugin(Regions.create());
        // Regions need the duration first, otherwise they all collapse at 0:00.
        inst.once("decode", () => {
          if (cancelled) return;
          track.hooks.forEach((h, i) => {
            const r = regions.addRegion({ id: h.hook_id, start: h.start_sec, end: h.end_sec, color: COLORS[i % 3],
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

  // A hook starts: its card gives a small press, the other regions on the waveform step back.
  useEffect(() => {
    regionsRef.current.forEach((r, id) => r.element?.part.toggle("dim", active !== null && id !== active));
    const card = cards.current?.children[track.hooks.findIndex((h) => h.hook_id === active)];
    if (card && !calm()) card.animate([
      { transform: "none", easing: "ease-out" },
      { transform: "scale(0.97)", offset: 0.25, easing: springEase() },
      { transform: "none" },
    ], { duration: 320, composite: "add" });
  }, [active, track.hooks]);

  // Going compact (Generate) removes the reasons and the Generate button. They fade out first
  // (inert, EXIT_MS) while each card's bottom edge clips up to its compact height, then leave.
  // Meanwhile the section below waits invisible (data-leaving, see .fx-next in globals.css).
  // Results that come in sooner (a demo job is often done at once) end the exit: the winner
  // must land in the final layout.
  const gen = useRef<HTMLButtonElement>(null);
  const [gone, setGone] = useState(compact);
  const [wasCompact, setWasCompact] = useState(compact);
  if (compact !== wasCompact) { setWasCompact(compact); setGone(compact && calm()); }
  useEffect(() => {
    if (!compact || gone) return;
    const t = setTimeout(() => setGone(true), EXIT_MS);
    return () => clearTimeout(t);
  }, [compact, gone]);
  const leaving = compact && !gone && !hasResults;
  const extras = !compact || leaving;

  useLayoutEffect(() => {
    const row = cards.current;
    if (!leaving || !row || calm()) return;
    const els = Array.from(row.children) as HTMLElement[];
    // Height each card keeps without its reason line.
    const own = els.map((el) => {
      const reason = el.lastElementChild as HTMLElement | null;
      if (!reason) return el.offsetHeight;
      const top = reason.offsetParent === el ? reason.offsetTop : reason.offsetTop - el.offsetTop;
      return top - parseFloat(getComputedStyle(reason).marginTop) + parseFloat(getComputedStyle(el).paddingBottom);
    });
    // Cards on one row keep the tallest of them. What is below a row that gets shorter (stacked
    // cards on phones, the button) rises by as much, so when the extras go, the layout they leave
    // is the one already on screen.
    const keep = (top: number) => Math.max(...els.map((o, j) => (o.offsetTop === top ? own[j] : 0)));
    const loss = new Map(els.map((el) => [el.offsetTop, Math.max(0, el.offsetHeight - keep(el.offsetTop))]));
    const above = (top: number) => [...loss].reduce((sum, [t, l]) => (t < top ? sum + l : sum), 0);
    // The fade starts from wherever the entrance is (G can come before the button has faded in).
    const fading = [...els.map((el) => el.lastElementChild), gen.current].filter((e) => e !== null);
    const from = fading.map((el) => getComputedStyle(el).opacity);
    const timing = { duration: EXIT_MS, easing: EASE_IN, fill: "forwards" } as const;
    const anims: Animation[] = [];
    const rise = (el: Element, by: number) => {
      if (by > 0) anims.push(el.animate([{ transform: "none" }, { transform: `translateY(${-by}px)` }],
        { ...timing, composite: "add" }));
    };
    els.forEach((el) => {
      anims.push(el.animate([
        { clipPath: "inset(0 0 0 0 round 0.75rem)" },
        { clipPath: `inset(0 0 ${loss.get(el.offsetTop) ?? 0}px 0 round 0.75rem)` },
      ], timing));
      rise(el, above(el.offsetTop));
    });
    fading.forEach((el, i) => anims.push(el.animate([{ opacity: from[i] }, { opacity: 0 }], timing)));
    if (gen.current) rise(gen.current, above(Infinity));
    return () => anims.forEach((a) => a.cancel());
  }, [leaving]);

  return (
    <section data-leaving={leaving || undefined} className={compact ? "mb-6" : "mb-8"}>
      <div className="fx-fade flex flex-wrap items-baseline gap-x-4 gap-y-1 mb-3">
        <h2 className="font-display text-[clamp(1.5rem,2.6vw,2.6rem)] font-bold">{track.title}</h2>
        <span className="text-lg font-semibold text-mute"><span aria-hidden className="mr-2 text-hi">▼</span>{track.bpm} BPM · {fmt(track.duration_sec)}</span>
      </div>

      {waveOk ? (
        <div ref={box} className="fx-fade fx-wave h-[16dvh] min-h-24 rounded-xl bg-panel p-2" />
      ) : (
        <audio ref={audio} src={track.audio_url} preload="auto" />
      )}

      <div ref={cards} className="fx-hooks mt-4 grid grid-cols-1 sm:grid-cols-3 gap-3 sm:gap-4">
        {track.hooks.map((h, i) => (
          <button key={h.hook_id} onClick={() => play(h.hook_id)} aria-pressed={active === h.hook_id}
            className={`fx-lift relative rounded-xl p-4 text-left
              ${active === h.hook_id ? "bg-hi text-black" : "bg-panel hover:bg-[#222]"}`}>
            {/* a line draws itself around the best hook (video-shotcraft "draw-svg-trace").
                First child on purpose: the Generate exit treats the last child as the reason line. */}
            {i === 0 && !compact && (
              <svg aria-hidden className="pointer-events-none absolute inset-0 h-full w-full text-hi">
                <rect className="fx-trace fx-trace-hook" pathLength={1} x="1.5" y="1.5" rx="11" fill="none"
                      stroke="currentColor" strokeWidth="3" style={{ width: "calc(100% - 3px)", height: "calc(100% - 3px)" }} />
              </svg>
            )}
            <span className="flex items-center justify-between">
              <span className="font-display text-[clamp(2rem,3.2vw,3.4rem)] font-bold leading-none"><CountUp text={String(h.score)} delay={150 + i * 60} /></span>
              <span className="flex items-center gap-2 text-lg">
                {active === h.hook_id ? "■ Stop" : "▶ Ascultă"} <kbd>{i + 1}</kbd>
              </span>
            </span>
            <span className="mt-2 flex items-center gap-2 text-xl font-semibold">
              <span className={`inline-block size-3 rounded-full ${active === h.hook_id ? "bg-black" : DOT[i % 3]}`} />
              Hook {i + 1} · {h.label} · {fmt(h.start_sec)}
            </span>
            {extras && (
              <span aria-hidden={leaving || undefined}
                className={`fx-fade block text-lg mt-1 ${active === h.hook_id ? "opacity-80" : "text-mute"}`}>
                {h.reason}
              </span>
            )}
          </button>
        ))}
      </div>

      {extras && (
        <button ref={gen} onClick={onGenerate} disabled={busy} inert={leaving} aria-hidden={leaving || undefined}
          className={`fx-gen mt-6 w-full sm:w-auto rounded-full uppercase tracking-wide bg-hi px-8 py-4 text-2xl font-bold text-black hover:brightness-110 disabled:opacity-50`}>
          {busy || leaving ? "Pornesc…" : "Generează 9 variante"} <kbd className="ml-2 border-black/40">G</kbd>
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
