"use client";
import { useRef, useState } from "react";
import type { ModelInfo, Results } from "@/lib/types";
import * as api from "@/lib/api";
import { errText } from "@/lib/scoreUi";
import ModelBadge from "./ModelBadge";

const MAX_CSV = 1024 * 1024;  // same limit as the backend
type Action = "sample" | "file" | "reset";

// Default model vs model calibrated on the user's own results (CSV). After any change, re-score the track.
export default function DataUploadCard({ trackId, model, onModel, onResults }: {
  trackId: string | null;              // null = no results yet: only the model changes
  model: ModelInfo | null;
  onModel: (m: ModelInfo) => void;
  onResults: (r: Results) => void;
}) {
  const [busy, setBusy] = useState<Action | null>(null);
  const [error, setError] = useState<{ action: Action; text: string } | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);

  const apply = async (action: Action, fn: () => Promise<ModelInfo>) => {
    if (busy) return;
    setBusy(action); setError(null);
    let changed = false;
    try {
      const m = await fn();
      onModel(m); changed = true;
      if (trackId) onResults(await api.rescore(trackId));
    } catch (e) {
      const text = changed ? `Modelul s-a schimbat, dar scorurile nu s-au recalculat: ${errText(e)}` : errText(e);
      setError({ action, text });
    } finally {
      setBusy(null);
    }
  };

  const onFile = (f: File | undefined) => {
    if (fileInput.current) fileInput.current.value = "";  // same file can be picked again
    if (!f) return;
    if (f.size > MAX_CSV) { setError({ action: "file", text: "Fișierul CSV are peste 1 MB." }); return; }
    apply("file", () => api.uploadModel(f));
  };

  const adapted = model?.kind === "adapted";
  const errFor = (a: Action) => error?.action === a && (
    <p role="alert" className="mt-2 rounded-lg bg-red-700 px-3 py-1 text-lg">{error.text}</p>
  );
  const spin = (a: Action) => busy === a && (
    <span className="size-4 animate-spin rounded-full border-2 border-current border-t-transparent" aria-hidden />
  );
  const btn = "inline-flex items-center gap-2 rounded-xl px-4 py-2 text-lg disabled:opacity-50";

  return (
    <section id="model" className="mt-8 rounded-2xl bg-panel p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 className="font-display text-2xl font-bold">Modelul de scor</h3>
        <ModelBadge model={model} />
      </div>
      <p className="mt-2 text-lg leading-snug text-mute">
        Scorul e o euristică explicabilă, nu o predicție de vizualizări. Încarcă rezultatele reale ale clipurilor tale
        (CSV după modelul nostru) și regulile se ajustează pe ce a mers la publicul tău.
        {!trackId && " Scorurile se actualizează după ce generezi variantele."}
      </p>

      {adapted && model.sample && (
        <p className="mt-3 inline-block rounded-lg border-2 border-hi px-3 py-1 text-lg font-bold text-hi">
          Date inventate, doar pentru demo
        </p>
      )}

      {adapted && (
        <div className="mt-3 flex items-center gap-3 text-lg">
          <span>Încredere</span>
          <div className="h-3 w-40 overflow-hidden rounded-full bg-line" aria-hidden>
            <div className="fx-grow h-3 rounded-full bg-hi" style={{ width: `${Math.round(model.confidence * 100)}%` }} />
          </div>
          <span className="tabular-nums">{Math.round(model.confidence * 100)}%</span>
          <span className="text-mute">({model.n_videos} clipuri)</span>
        </div>
      )}

      {model && model.changes.length > 0 && (
        <ul className="mt-3 list-disc space-y-1 pl-6 text-lg leading-snug">
          {model.changes.map((c) => <li key={c}>{c}</li>)}
        </ul>
      )}

      <div className="mt-4 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div>
          <a href="/sample/hooklab-template.csv" download className={`${btn} bg-line hover:bg-[#3a3a3a]`}>
            Descarcă modelul CSV
          </a>
        </div>
        <div>
          <button onClick={() => apply("sample", () => api.uploadModel())} disabled={!!busy}
            className={`${btn} bg-hi font-bold text-black hover:brightness-110`}>
            {spin("sample")} Încarcă datele exemplu
          </button>
          {errFor("sample")}
        </div>
        <div>
          <input ref={fileInput} type="file" accept=".csv,text/csv" className="sr-only" id="model-csv"
            onChange={(e) => onFile(e.target.files?.[0])} disabled={!!busy} />
          <label htmlFor="model-csv" aria-disabled={!!busy}
            className={`${btn} cursor-pointer bg-line hover:bg-[#3a3a3a] ${busy ? "pointer-events-none opacity-50" : ""}`}>
            {spin("file")} Încarcă CSV-ul tău
          </label>
          {errFor("file")}
        </div>
        <div>
          <button onClick={() => apply("reset", api.resetModel)} disabled={!!busy || !adapted}
            className={`${btn} bg-line hover:bg-[#3a3a3a]`}>
            {spin("reset")} Revino la modelul implicit
          </button>
          {errFor("reset")}
        </div>
      </div>
    </section>
  );
}
