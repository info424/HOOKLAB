"use client";
// v2: optional second upload (the artist's own video), shown once a track is loaded.
import { useEffect, useRef, useState } from "react";
import type { Track } from "@/lib/types";
import * as api from "@/lib/api";

const MAX_VIDEO = 100 * 1024 * 1024;  // same limit as the backend (CONTRACT.md v2)

export default function VideoUpload({ trackId, onTrack }: { trackId: string; onTrack: (t: Track) => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [rights, setRights] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const alive = useRef(true);  // "Piesă nouă" unmounts us: a late answer must not bring the old track back
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);

  const send = async (f: File) => {
    setBusy(true); setErr(null);
    try {
      const t = await api.uploadVideo(trackId, f);
      if (!alive.current) return;
      if (!t.video) throw new Error("Serverul nu a întors analiza video-ului. Încearcă din nou.");
      onTrack(t);
    } catch (e) {
      if (alive.current) setErr((e as Error).message);
    } finally {
      if (alive.current) setBusy(false);
    }
  };

  const pick = (f?: File) => {
    setErr(null);
    if (!f) return;
    if (!/\.(mp4|mov)$/i.test(f.name)) { setErr("Alege un fișier MP4 sau MOV."); return; }
    if (f.size > MAX_VIDEO) { setErr("Video-ul are peste 100 MB."); return; }
    setFile(f);
  };

  return (
    <section className="mb-6 rounded-xl bg-panel p-4 pop-in" aria-busy={busy}>
      <h3 className="text-xl font-semibold">Adaugă video-ul tău (opțional)</h3>
      <p className="mt-1 text-lg text-mute">
        MP4 sau MOV, maxim 100 MB și 3 minute. Găsim 3 momente bune din el, câte unul pentru fiecare hook.
      </p>

      <div className="mt-3 flex flex-wrap items-center gap-3">
        <label className={`rounded-xl bg-line px-4 py-2 text-lg ${busy ? "cursor-wait opacity-50" : "cursor-pointer hover:bg-[#3a3a3a]"}`}>
          {file ? "Alt fișier" : "Alege video-ul"}
          <input type="file" accept="video/mp4,video/quicktime,.mp4,.mov" className="sr-only" disabled={busy}
                 onChange={(e) => { pick(e.target.files?.[0]); e.target.value = ""; }} />
        </label>
        {file && <span className="max-w-[24rem] truncate text-lg">{file.name}</span>}

        <label className="flex cursor-pointer items-center gap-3 text-lg">
          <input type="checkbox" checked={rights} disabled={busy} onChange={(e) => setRights(e.target.checked)}
                 className="size-6 accent-[#56ff50]" />
          Am drepturile asupra acestui video
        </label>

        <button onClick={() => file && send(file)} disabled={!file || !rights || busy}
          className="rounded-xl bg-white px-5 py-2 text-lg font-bold text-black hover:bg-hi disabled:opacity-40">
          Încarcă video-ul
        </button>

        {/* Mock mode has no real file to send: the mock uploadVideo ignores the file and returns the mock video. */}
        {api.MOCK && (
          <button onClick={() => send(new File([], "demo.mp4", { type: "video/mp4" }))} disabled={busy}
            className="rounded-xl border border-line px-5 py-2 text-lg hover:bg-[#222] disabled:opacity-40">
            Folosește video-ul demo
          </button>
        )}

        {busy && (
          <span className="flex items-center gap-3 text-lg">
            <span className="size-5 animate-spin rounded-full border-4 border-hi border-t-transparent" />
            Analizez video-ul…
          </span>
        )}
      </div>

      {err && <p role="alert" className="mt-3 rounded-lg bg-red-700 px-3 py-2 text-lg">{err}</p>}
    </section>
  );
}
