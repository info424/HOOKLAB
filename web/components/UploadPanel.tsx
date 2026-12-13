"use client";
import { useState } from "react";

// Words come into focus one after another (video-shotcraft "blur-slide").
const words = (line: string, from: number) => line.split(" ").map((w, i) => (
  <span key={i}><span className="fx-word" style={{ animationDelay: `${(from + i) * 45}ms` }}>{w}</span>{" "}</span>
));

export default function UploadPanel({ busy, onUpload, onDemo }:
  { busy: boolean; onUpload: (f: File, notes: string) => void; onDemo: () => void }) {
  const [notes, setNotes] = useState("");
  const [over, setOver] = useState(false);
  const pick = (f?: File) => { if (f && !busy) onUpload(f, notes); };

  return (
    <section className="mx-auto w-full max-w-4xl fx-quiet">
      <p className="font-display text-[clamp(1.6rem,3.2vw,3rem)] font-bold leading-tight mb-6">
        {words("Încarci piesa. Primești hook-ul,", 0)}<br className="hidden sm:block" />
        {words("9 clipuri și pe cel de postat primul.", 5)}
      </p>

      <label
        onDragOver={(e) => { e.preventDefault(); setOver(true); }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => { e.preventDefault(); setOver(false); pick(e.dataTransfer.files[0]); }}
        aria-busy={busy}
        className={`relative overflow-hidden flex min-h-[28dvh] cursor-pointer flex-col items-center justify-center gap-3 rounded-2xl border-4 border-dashed p-8 text-center transition-colors
          ${over ? "border-hi bg-hi/5" : "border-line hover:border-mute"} ${busy ? "cursor-wait" : ""}`}>
        {/* analysing: corner brackets and a scan light (video-shotcraft "scan-bracket-sweep") */}
        {busy && (
          <span aria-hidden className="pointer-events-none absolute inset-0">
            <span className="fx-scan absolute inset-3 overflow-hidden rounded-xl" />
            {["left-3 top-3 border-l-4 border-t-4", "right-3 top-3 border-r-4 border-t-4",
              "left-3 bottom-3 border-l-4 border-b-4", "right-3 bottom-3 border-r-4 border-b-4"].map((c, i) => (
              <span key={c} className={`fx-bracket absolute size-9 border-hi ${c}`} style={{ animationDelay: `${i * 60}ms` }} />
            ))}
          </span>
        )}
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
        className="mt-4 rounded-full bg-hi px-7 py-3 text-xl font-bold uppercase tracking-wide text-black hover:brightness-110 disabled:opacity-50">
        Folosește piesa demo <kbd className="ml-2 border-black/40">D</kbd>
      </button>
    </section>
  );
}
