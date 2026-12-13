"use client";
// After the 9 clips are made they stand in a slowly turning ring (adapted from video-shotcraft
// "carousel-3d"): it docks one clip at a time, the front clip is lit and named below. Click the front
// clip to play it, a side clip (or ‹ ›, or ← → while focused) to turn the ring to it. The ring stops
// while a clip plays, while the pointer or focus is on it, and never turns by itself under reduced motion.
import { useEffect, useState, type CSSProperties } from "react";
import type { Results } from "@/lib/types";
import { STYLE_NAME } from "@/lib/labels";
import { calm } from "@/lib/motion";

const DOCK_MS = 3200;
const mod = (a: number, n: number) => ((a % n) + n) % n;
const hookName = (id: string) => `Hook ${id.replace(/\D/g, "") || id}`;

export default function VariantCarousel({ results }: { results: Results }) {
  const list = results.variants;               // sorted by score: the winner is first and starts in front
  const n = list.length;
  const step = 360 / n;
  const [turn, setTurn] = useState(0);         // never wrapped, so the ring always takes the short way
  const [playing, setPlaying] = useState<string | null>(null);
  const [hold, setHold] = useState(false);
  const front = mod(turn, n);
  const v = list[front];

  useEffect(() => {
    if (hold || playing || n < 2 || calm()) return;
    const t = setTimeout(() => setTurn((x) => x + 1), DOCK_MS);
    return () => clearTimeout(t);
  }, [turn, hold, playing, n]);

  const by = (d: number) => { setPlaying(null); setTurn((x) => x + d); };
  const goTo = (i: number) => {
    let d = mod(i - front, n);
    if (d > n / 2) d -= n;
    by(d);
  };
  const play = (id: string) => {
    if (playing === id) { setPlaying(null); return; }
    document.querySelectorAll("video").forEach((o) => o.pause());   // one clip with sound at a time
    setPlaying(id);
  };

  if (!v) return null;
  const stage = { "--w": "clamp(8.5rem, 15vw, 13rem)", "--r": "calc(var(--w) * 1.9)" } as CSSProperties;

  return (
    <section aria-roledescription="carusel" aria-label="Cele 9 variante"
      onPointerEnter={() => setHold(true)} onPointerLeave={() => setHold(false)}
      onFocus={() => setHold(true)} onBlur={(e) => { if (!e.currentTarget.contains(e.relatedTarget)) setHold(false); }}
      onKeyDown={(e) => {
        if (e.key === "ArrowLeft") { e.preventDefault(); by(-1); }
        if (e.key === "ArrowRight") { e.preventDefault(); by(1); }
      }}
      className="mb-8">
      <div style={stage}
        className="relative h-[calc(var(--w)*16/9+4rem)] overflow-hidden [perspective:calc(var(--w)*7)]">
        {/* soft light under the front clip */}
        <div aria-hidden className="absolute inset-x-0 bottom-0 h-1/3 bg-[radial-gradient(closest-side,rgba(86,255,80,0.16),transparent)]" />
        <div className="fx-ring-in absolute left-1/2 top-6 h-[calc(var(--w)*16/9)] w-[var(--w)] -translate-x-1/2 [transform-style:preserve-3d]">
          <div className="absolute inset-0 [transform-style:preserve-3d]"
            style={{ transform: "translateZ(calc(var(--r) * -1)) rotateX(-6deg)" }}>
            <div className="fx-ring absolute inset-0 [transform-style:preserve-3d]" style={{ transform: `rotateY(${-turn * step}deg)` }}>
              {list.map((c, i) => {
                const d = Math.min(mod(i - front, n), mod(front - i, n));
                const isFront = d === 0;
                return (
                  <div key={c.variant_id}
                    className="fx-ring-card absolute inset-0 [backface-visibility:hidden]"
                    style={{
                      transform: `rotateY(${i * step}deg) translateZ(calc(var(--r) + ${isFront ? 2.5 : 0}rem))`,
                      visibility: d > 2 ? "hidden" : "visible",
                    }}>
                    <button type="button" tabIndex={d === 0 ? 0 : -1}
                      onClick={() => (isFront ? play(c.variant_id) : goTo(i))}
                      aria-label={isFront
                        ? `${playing === c.variant_id ? "Oprește" : "Pornește"} varianta ${i + 1}: ${hookName(c.hook_id)}, ${STYLE_NAME[c.style] ?? c.style}, scor ${c.score}`
                        : `Adu în față varianta ${i + 1}`}
                      className={`relative block h-full w-full overflow-hidden rounded-2xl bg-panel bg-cover bg-center text-left
                        ${isFront ? "ring-4 ring-hi" : ""}`}
                      style={{ backgroundImage: `url(${c.thumb_url})` }}>
                      {isFront && playing === c.variant_id ? (
                        <video src={c.video_url} poster={c.thumb_url} autoPlay playsInline controls
                          onEnded={() => setPlaying(null)} onClick={(e) => e.stopPropagation()}
                          className="absolute inset-0 h-full w-full bg-black object-cover" />
                      ) : (
                        <>
                          <span className="absolute inset-x-0 bottom-0 h-1/2 bg-gradient-to-t from-black/90 to-transparent" />
                          <span className={`absolute left-2 top-2 rounded-full px-3 py-0.5 text-base font-bold ${i === 0 ? "bg-hi text-black" : "bg-black/70"}`}>
                            {i === 0 ? "Câștigătoare" : `#${i + 1}`}
                          </span>
                          {isFront && (
                            <span className="absolute inset-0 grid place-items-center">
                              <span className="grid size-14 place-items-center rounded-full bg-black/60 text-2xl">▶</span>
                            </span>
                          )}
                          <span className="absolute bottom-2 left-3 font-display text-[clamp(2.2rem,3vw,3.2rem)] leading-none">{c.score}</span>
                        </>
                      )}
                      {/* clips further back step into the dark */}
                      <span aria-hidden className="pointer-events-none absolute inset-0 bg-ink transition-opacity duration-700"
                        style={{ opacity: [0, 0.5, 0.75][d] ?? 1 }} />
                    </button>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </div>

      <div className="mt-2 flex items-center justify-center gap-4 sm:gap-8">
        <button type="button" onClick={() => by(-1)} aria-label="Varianta anterioară"
          className="grid size-14 shrink-0 place-items-center rounded-full bg-line text-3xl hover:bg-[#333]">‹</button>
        <div aria-live="polite" className="min-w-0 max-w-[36rem] flex-1 text-center">
          <p className="text-lg text-mute">{front + 1} din {n}</p>
          <p className="font-display text-[clamp(1.8rem,2.6vw,2.6rem)] leading-tight">
            {hookName(v.hook_id)} · {STYLE_NAME[v.style] ?? v.style} · <span className="text-hi">{v.score}</span>
          </p>
          <p className="mt-1 text-lg leading-snug text-mute line-clamp-2">{v.reason}</p>
        </div>
        <button type="button" onClick={() => by(1)} aria-label="Varianta următoare"
          className="grid size-14 shrink-0 place-items-center rounded-full bg-line text-3xl hover:bg-[#333]">›</button>
      </div>
    </section>
  );
}
