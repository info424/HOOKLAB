import type { CaptionAnalysis } from "@/lib/types";
import { EVIDENCE } from "@/lib/scoreUi";

// Breakdown of the caption part (max 20) into the 5-criterion rubric. Nothing for v1 data.
export default function CaptionCriteria({ a, compact = false }: { a?: CaptionAnalysis; compact?: boolean }) {
  if (!a || !a.criteria?.length) return null;
  return (
    <div className="text-base">
      <p className="mb-1 flex flex-wrap items-center gap-2">
        <span className={`rounded-md px-2 py-0.5 font-bold ${a.source === "ai" ? "bg-hi text-black" : "bg-line"}`}>
          {a.source === "ai" ? "scor AI" : "scor euristic"}
        </span>
        {a.edited && <span className="text-mute">text scris de tine</span>}
      </p>
      <ul className="space-y-1">
        {a.criteria.map((c) => (
          <li key={c.key} className={compact ? "" : "grid grid-cols-[minmax(0,1fr)_6rem_3.5rem] items-center gap-x-3"}>
            <span className="leading-tight">
              {c.label} <span className="whitespace-nowrap text-mute">· {EVIDENCE[c.evidence] ?? c.evidence}</span>
            </span>
            <span className={`flex items-center gap-2 ${compact ? "mt-0.5" : "contents"}`}>
              <span className="block h-2 flex-1 overflow-hidden rounded-full bg-line">
                <span className="block h-2 rounded-full bg-hi" style={{ width: `${c.max ? Math.min(100, (c.points / c.max) * 100) : 0}%` }} />
              </span>
              <span className="text-right tabular-nums">{c.points}/{c.max}</span>
            </span>
          </li>
        ))}
      </ul>
      {a.reason && <p className="mt-1 leading-snug text-mute">{a.reason}</p>}
    </div>
  );
}
