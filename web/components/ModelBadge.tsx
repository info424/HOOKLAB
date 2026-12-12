import type { ModelInfo } from "@/lib/types";

// "Model implicit" (grey) or "Model calibrat pe datele tale · N clipuri" (yellow).
export default function ModelBadge({ model }: { model: ModelInfo | null | undefined }) {
  const adapted = model?.kind === "adapted";
  return (
    <span className="inline-flex flex-wrap items-center gap-2">
      <span className={`whitespace-nowrap rounded-md px-2 py-0.5 text-base font-bold
        ${adapted ? "bg-hi text-black" : "bg-line text-mute"}`}>
        {adapted ? `Model calibrat pe datele tale · ${model.n_videos} clipuri` : "Model implicit"}
      </span>
      {adapted && model.sample && (
        <span className="whitespace-nowrap rounded-md border border-hi px-2 py-0.5 text-base text-hi">date exemplu</span>
      )}
    </span>
  );
}
