import { signed } from "@/lib/scoreUi";

// "+N" / "−N" versus the default model. Renders nothing when there is no difference (or v1 data).
export default function ScoreDelta({ score, scoreDefault, className = "" }:
  { score: number; scoreDefault?: number; className?: string }) {
  if (scoreDefault === undefined || scoreDefault === score) return null;
  const d = score - scoreDefault;
  return (
    <span title={`Față de modelul implicit (${scoreDefault})`}
      className={`inline-block whitespace-nowrap rounded-md px-2 py-0.5 text-base font-bold tabular-nums
        ${d > 0 ? "bg-hi text-black" : "bg-line text-white"} ${className}`}>
      {signed(d)} <span className="font-normal">vs implicit</span>
    </span>
  );
}
