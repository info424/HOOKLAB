"use client";
import { useRef } from "react";
import type { Job, Results } from "@/lib/types";
import { ENTER_AFTER_EXIT, useGridMotion, useGrowReveal } from "@/lib/motion";
import VariantCard from "./VariantCard";

export default function VariantGrid({ job, results, title, onResults }:
  { job: Job; results: Results | null; title?: string; onResults?: (r: Results) => void }) {
  const list = results ? results.variants : job.variants;
  const failed = job.status === "failed";
  const pending = results || failed ? 0 : Math.max(0, job.total - job.done);
  // Placeholders are named by their slot: a new card takes over its own placeholder's place
  // instead of pushing the remaining placeholders aside.
  const slots = Array.from({ length: pending }, (_, i) => `#${list.length + i}`);
  const grid = useRef<HTMLDivElement>(null);
  const bar = useRef<HTMLDivElement>(null);
  useGridMotion(grid, [...list.map((v) => v.variant_id), ...slots], ENTER_AFTER_EXIT);
  useGrowReveal(bar, job.progress);

  return (
    <section className="fx-next">
      {title && <h3 className="font-display text-2xl font-bold mb-3">{title}</h3>}
      {!results && !failed && (
        <div className="mb-4" aria-live="polite">
          <p className="text-2xl mb-2">Generez variantele: <b>{job.done}</b> din {job.total}</p>
          <div className="h-4 w-full overflow-hidden rounded-full bg-line">
            <div ref={bar} className="h-4 rounded-full bg-hi" style={{ width: `${job.progress * 100}%` }} />
          </div>
        </div>
      )}
      {/* auto-fill: as many 9:16 cards per row as the screen fits, never tiny */}
      <div ref={grid} className="grid gap-3 sm:gap-4 grid-cols-[repeat(auto-fill,minmax(min(42vw,11rem),1fr))]">
        {list.map((v, i) => (
          <VariantCard key={v.variant_id} v={v} rank={results ? i + 1 : undefined}
                       winner={v.variant_id === results?.winner_variant_id}
                       trackId={results?.track_id} onResults={results ? onResults : undefined} />
        ))}
        {slots.map((k) => (
          <div key={k} className="fx-scan relative aspect-[9/16] overflow-hidden rounded-xl bg-panel" />
        ))}
      </div>
    </section>
  );
}
