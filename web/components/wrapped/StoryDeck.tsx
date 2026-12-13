"use client";
// Beach Please Wrapped, step 3: 4 full-height story slides. Tap right 2/3 = next, left 1/3 = back, arrows too.
import { useEffect, useState } from "react";
import type { WrappedSlide } from "@/lib/types";

const SLIDE_MS = 3000;

// Pick black or white text, whichever has the higher WCAG contrast on this background.
function textColor(hex: string): string {
  const m = /^#?([0-9a-f]{6})$/i.exec(hex.trim());
  if (!m) return "#ffffff";
  const n = parseInt(m[1], 16);
  const lin = (c: number) => { const s = c / 255; return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4; };
  const L = 0.2126 * lin((n >> 16) & 255) + 0.7152 * lin((n >> 8) & 255) + 0.0722 * lin(n & 255);
  return 1.05 / (L + 0.05) >= (L + 0.05) / 0.05 ? "#ffffff" : "#000000";
}

export default function StoryDeck({ slides, nickname, note, onDone }: {
  slides: WrappedSlide[];
  nickname: string;
  note?: string | null;          // e.g. "Wrapped-ul demo" when we fell back
  onDone: () => void;
}) {
  const [idx, setIdx] = useState(0);
  const last = slides.length - 1;
  const next = () => (idx >= last ? onDone() : setIdx(idx + 1));
  const prev = () => setIdx(Math.max(0, idx - 1));

  // Auto-advance: the timer restarts on every slide change, so a tap gives the new slide its full 3 s.
  useEffect(() => {
    const t = setTimeout(() => (idx >= last ? onDone() : setIdx(idx + 1)), SLIDE_MS);
    return () => clearTimeout(t);
  }, [idx, last, onDone]);

  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (e.key === "ArrowRight" || e.key === " ") { e.preventDefault(); if (idx >= last) onDone(); else setIdx(idx + 1); }
      else if (e.key === "ArrowLeft") { e.preventDefault(); setIdx((i) => Math.max(0, i - 1)); }
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [idx, last, onDone]);

  const s = slides[idx];
  if (!s) return null;
  const fg = textColor(s.color);

  return (
    <section
      aria-roledescription="poveste"
      aria-label={`Slide ${idx + 1} din ${slides.length}`}
      onClick={(e) => {
        const r = e.currentTarget.getBoundingClientRect();
        if (e.clientX - r.left < r.width / 3) prev(); else next();
      }}
      className="relative flex h-dvh cursor-pointer select-none flex-col overflow-hidden px-6 pb-10 pt-6 transition-colors duration-300 motion-reduce:transition-none"
      style={{ background: s.color, color: fg }}
    >
      {/* Instagram-style progress bars (the only element allowed to be tiny) */}
      <div className="flex gap-1.5" aria-hidden>
        {slides.map((_, i) => (
          <div key={i} className="h-1 flex-1 overflow-hidden rounded-full" style={{ background: `${fg}40` }}>
            {i < idx && <div className="h-full w-full" style={{ background: fg }} />}
            {i === idx && <div key={idx} className="story-fill h-full" style={{ background: fg }} />}
          </div>
        ))}
      </div>
      <div className="mt-4 flex items-center justify-between gap-3 text-[18px] font-semibold">
        <span className="truncate">@{nickname} · Beach, Please! Wrapped</span>
        {note && <span className="shrink-0 rounded-md px-2 py-0.5" style={{ border: `1px solid ${fg}` }}>{note}</span>}
      </div>

      <div key={idx} className="pop-in flex flex-1 flex-col justify-center">
        <p className="font-display text-[clamp(48px,15vw,72px)] font-bold leading-[0.95] break-words">{s.big}</p>
        <p className="mt-5 text-[24px] font-medium leading-snug">{s.line}</p>
      </div>

      <p className="text-center text-[18px] opacity-80">
        {idx < last ? "Atinge pentru următorul" : "Atinge pentru clipul tău"} · {idx + 1}/{slides.length}
      </p>
    </section>
  );
}
