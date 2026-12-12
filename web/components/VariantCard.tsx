"use client";
import { useRef, useState } from "react";
import type { Variant } from "@/lib/types";
import { STYLE_NAME } from "@/lib/labels";

export default function VariantCard({ v, winner, rank }: { v: Variant; winner: boolean; rank?: number }) {
  const ref = useRef<HTMLVideoElement>(null);
  const [playing, setPlaying] = useState(false);

  const toggle = () => {
    const el = ref.current;
    if (!el) return;
    if (el.paused) {
      // only one clip with sound at a time
      document.querySelectorAll("video").forEach((o) => { if (o !== el) o.pause(); });
      el.muted = false; el.currentTime = 0; el.play().catch(() => {});
    } else el.pause();
  };

  return (
    <figure className={`fx-lift relative overflow-hidden rounded-xl bg-panel ${winner ? "ring-4 ring-hi" : ""}`}>
      {winner && (
        <span className="fx-badge absolute left-2 top-2 z-10 rounded-md bg-hi px-2 py-0.5 text-base font-bold text-black">CÂȘTIGĂTOARE</span>
      )}
      {rank !== undefined && !winner && (
        <span className="fx-badge absolute left-2 top-2 z-10 rounded-md bg-black/70 px-2 py-0.5 text-base font-bold">#{rank}</span>
      )}
      <button onClick={toggle} className="relative block w-full" aria-label={`Redă ${v.variant_id}`}>
        <video ref={ref} src={v.video_url} poster={v.thumb_url} playsInline preload="metadata"
               onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)} onEnded={() => setPlaying(false)}
               className="aspect-[9/16] w-full bg-black object-cover" />
        {!playing && (
          <span className="absolute inset-0 grid place-items-center">
            <span className="grid size-14 place-items-center rounded-full bg-black/60 text-2xl">▶</span>
          </span>
        )}
      </button>
      <figcaption className="p-3">
        <div className="flex items-baseline justify-between gap-2">
          <span className={`font-display text-[clamp(2rem,3vw,3.2rem)] font-bold leading-none ${winner ? "text-hi" : ""}`}>{v.score}</span>
          <span className="text-base uppercase tracking-wide text-mute">{v.hook_id} · {STYLE_NAME[v.style] ?? v.style}</span>
        </div>
        <p className="mt-1 text-base leading-snug text-mute line-clamp-2">{v.reason}</p>
      </figcaption>
    </figure>
  );
}
