"use client";
import { useState } from "react";

export default function UploadPanel({ busy, onUpload, onDemo }:
  { busy: boolean; onUpload: (f: File, notes: string) => void; onDemo: () => void }) {
  const [notes, setNotes] = useState("");
  const [over, setOver] = useState(false);
  const pick = (f?: File) => { if (f && !busy) onUpload(f, notes); };

  return (
    <section className="mx-auto w-full max-w-4xl fx-quiet">
      <p className="font-display text-[clamp(1.6rem,3.2vw,3rem)] font-bold leading-tight mb-6">
        Încarci piesa. Primești hook-ul,<br className="hidden sm:block" /> 9 clipuri și pe cel de postat primul.
      </p>

      <label
        onDragOver={(e) => { e.preventDefault(); setOver(true); }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => { e.preventDefault(); setOver(false); pick(e.dataTransfer.files[0]); }}
        aria-busy={busy}
        className={`flex min-h-[28dvh] cursor-pointer flex-col items-center justify-center gap-3 rounded-2xl border-4 border-dashed p-8 text-center transition-colors
          ${over ? "border-hi bg-hi/5" : "border-line hover:border-mute"} ${busy ? "cursor-wait" : ""}`}>
        {busy ? (
          <span className="fx-fade flex items-center gap-4 text-2xl sm:text-3xl">
            <span className="size-6 animate-spin rounded-full border-4 border-hi border-t-transparent" />
            Caut hook-urile…
          </span>
        ) : (
          <>
            <span className="fx-fade text-2xl sm:text-3xl font-semibold">Trage piesa aici sau apasă ca s-o alegi</span>
            <span className="fx-fade text-lg text-mute">MP3 sau WAV, maxim 20 MB</span>
          </>
        )}
        <input type="file" accept="audio/mpeg,audio/wav,.mp3,.wav" className="sr-only" disabled={busy}
               onChange={(e) => { pick(e.target.files?.[0]); e.target.value = ""; }} />
      </label>

      <textarea value={notes} onChange={(e) => setNotes(e.target.value)} disabled={busy}
        placeholder="Opțional: versurile refrenului, vibe-ul piesei"
        className="mt-4 w-full rounded-xl bg-panel p-4 text-lg placeholder:text-mute" rows={2} />

      <button onClick={onDemo} disabled={busy}
        className="mt-4 rounded-xl bg-white px-6 py-3 text-xl font-bold text-black hover:bg-hi disabled:opacity-50">
        Folosește piesa demo <kbd className="ml-2 border-black/40">D</kbd>
      </button>
    </section>
  );
}
