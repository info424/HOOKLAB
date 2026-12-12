"use client";
// v2: horizontal source videos are centre-cropped to 9:16 clips by the backend. The contract has no width/height,
// so the frame aspect comes from the filmstrip sprite: (naturalWidth / frames) / naturalHeight.
import { useEffect, useState } from "react";

const TARGET = 9 / 16;

export function useFrameAspect(url: string | undefined, frames: number | undefined): number | null {
  const key = url ? `${url}#${frames}` : "";
  const [got, setGot] = useState<{ key: string; aspect: number } | null>(null);
  useEffect(() => {
    if (!url) return;
    let live = true;
    const img = new Image();
    img.onload = () => {
      const n = Math.max(1, frames ?? 1);
      if (live && img.naturalHeight > 0) setGot({ key, aspect: img.naturalWidth / n / img.naturalHeight });
    };
    img.src = url;
    return () => { live = false; };
  }, [url, frames, key]);
  return got && got.key === key ? got.aspect : null;   // stale answer for an older video is ignored
}

export const isLandscape = (a: number | null): a is number => a !== null && a > 1.05;

// "16:9", "4:3", ... for common ratios, else the decimal ("1,85:1").
export function ratioLabel(a: number): string {
  const known: [number, string][] = [[16 / 9, "16:9"], [4 / 3, "4:3"], [3 / 2, "3:2"], [21 / 9, "21:9"], [1, "1:1"], [5 / 4, "5:4"]];
  const hit = known.find(([r]) => Math.abs(a - r) / r < 0.03);
  return hit ? hit[1] : `${a.toFixed(2).replace(".", ",")}:1`;
}

// One filmstrip tile (the one nearest `atSec`) with the centre 9:16 box bright and the cut-away sides dimmed.
export function CropPreview({ url, frames, aspect, atSec, durSec, color }: {
  url: string; frames: number; aspect: number; atSec: number; durSec: number; color: string;
}) {
  const n = Math.max(1, frames);
  const i = Math.min(n - 1, Math.max(0, Math.floor((atSec / Math.max(0.01, durSec)) * n)));
  const H = 96;                       // px; wide enough to read on a projector, small enough for the card
  const W = Math.round(H * aspect);
  const keep = Math.min(1, TARGET / aspect);   // kept fraction of the width
  const side = ((1 - keep) / 2) * 100;
  return (
    <div className="mt-3 flex items-center gap-3">
      <div className="relative shrink-0 overflow-hidden rounded-md" style={{
        width: W, height: H,
        backgroundImage: `url(${url})`,
        backgroundSize: `${n * 100}% 100%`,
        backgroundPosition: n > 1 ? `${(i / (n - 1)) * 100}% 0` : "center",
      }} aria-hidden>
        <div className="absolute inset-y-0 left-0 bg-black/70" style={{ width: `${side}%` }} />
        <div className="absolute inset-y-0 right-0 bg-black/70" style={{ width: `${side}%` }} />
        <div className="absolute inset-y-0 border-[3px]" style={{ left: `${side}%`, width: `${keep * 100}%`, borderColor: color }} />
      </div>
      <p className="text-lg text-mute">Clipul păstrează doar centrul (9:16)</p>
    </div>
  );
}
