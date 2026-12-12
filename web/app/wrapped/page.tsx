"use client";
// Beach Please Wrapped: pick shows -> generating -> 4 story slides -> video + share.
// Phone-shaped: everything lives in a centered column max 420 px wide (px, so "Ecran complet" can't blow it up).
import { useCallback, useEffect, useRef, useState } from "react";
import type { Lineup, Wrapped } from "@/lib/types";
import * as api from "@/lib/api";
import SetPicker from "@/components/wrapped/SetPicker";
import StoryDeck from "@/components/wrapped/StoryDeck";
import ShareBar from "@/components/wrapped/ShareBar";

type Stage = "pick" | "generating" | "stories" | "share";

const POLL_MS = 1000;
const TIMEOUT_MS = 60_000;
const MAX_POLL_FAILS = 3;   // consecutive network errors while polling before we give up
const DEMO_NOTE = "Wrapped-ul demo";
const LINES = ["Numărăm orele de lumini...", "Căutăm momentul tău...", "Tăiem pe beat...", "Aproape gata."];

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

export default function WrappedPage() {
  const [stage, setStage] = useState<Stage>("pick");
  const [lineup, setLineup] = useState<Lineup | null>(null);
  const [wrapped, setWrapped] = useState<Wrapped | null>(null);
  const [error, setError] = useState<string | null>(null);      // shown on the pick screen
  const [notice, setNotice] = useState<string | null>(null);    // why we fell back to the demo
  const [note, setNote] = useState<string | null>(null);        // "Wrapped-ul demo" badge
  const [progress, setProgress] = useState(0);
  const [line, setLine] = useState(0);
  const runId = useRef(0);                                       // ignores a run after "Fă altul" / unmount

  useEffect(() => {
    let live = true;
    api.getLineup()
      .then((l) => { if (live) setLineup(l); })
      .catch((e: Error) => { if (live) setError(`Nu am putut încărca programul. ${e.message}`); });
    return () => { live = false; };
  }, []);

  // Unmount cancels a run in flight (its responses are ignored).
  useEffect(() => {
    const run = runId;
    return () => { run.current++; };
  }, []);

  // A new waiting line every 2 s while generating.
  useEffect(() => {
    if (stage !== "generating") return;
    const t = setInterval(() => setLine((i) => Math.min(i + 1, LINES.length - 1)), 2000);
    return () => clearInterval(t);
  }, [stage]);

  async function go(nickname: string, setIds: string[]) {
    const id = ++runId.current;
    const alive = () => id === runId.current;
    const q = new URLSearchParams(window.location.search);
    const track_id = q.get("track") || "demo";
    const hook_id = q.get("hook") || "h1";

    setError(null); setNotice(null); setNote(null); setProgress(0.05); setLine(0);
    setStage("generating");

    let wrappedId: string | null = null;
    let failReason: string | null = null;
    try {
      const job = await api.createWrapped({ nickname, set_ids: setIds, track_id, hook_id });
      if (!alive()) return;
      wrappedId = job.wrapped_id ?? null;
      setProgress(Math.max(0.05, job.progress));
      if (job.status === "failed") failReason = job.error || "Generarea a eșuat.";
      else if (job.status !== "done") {
        const deadline = Date.now() + TIMEOUT_MS;
        let fails = 0;
        for (;;) {
          if (Date.now() > deadline) { failReason = "A durat prea mult."; break; }
          await sleep(POLL_MS);
          if (!alive()) return;
          try {
            const j = await api.getWrappedJob(job.job_id);
            if (!alive()) return;
            fails = 0;
            wrappedId = j.wrapped_id ?? wrappedId;
            setProgress(j.progress);
            if (j.status === "done") break;
            if (j.status === "failed") { failReason = j.error || "Generarea a eșuat."; break; }
          } catch (e) {
            if (++fails >= MAX_POLL_FAILS) { failReason = (e as Error).message; break; }
          }
        }
      }
    } catch (e) {
      if (!alive()) return;
      // BAD_INPUT (400): the backend's Romanian message goes next to the button, no fallback.
      if (e instanceof api.ApiRequestError && e.status === 400) {
        setError(e.message); setStage("pick"); return;
      }
      failReason = (e as Error).message;
    }

    if (!failReason && !wrappedId) failReason = "Serverul nu a trimis un Wrapped.";
    try {
      let w: Wrapped;
      if (!failReason && wrappedId) {
        try { w = await api.getWrapped(wrappedId); }
        catch (e) { failReason = (e as Error).message; w = await api.getWrapped("demo"); }
      } else {
        w = await api.getWrapped("demo");
      }
      if (!alive()) return;
      if (failReason) {
        setNotice(`Wrapped-ul tău nu a putut fi generat (${failReason}). Îți arătăm Wrapped-ul demo.`);
        setNote(DEMO_NOTE);
      }
      setProgress(1);
      setWrapped(w);
      setStage("stories");
    } catch (e) {
      if (!alive()) return;
      setError(`Nu am putut genera Wrapped-ul: ${failReason ?? (e as Error).message} Încearcă din nou.`);
      setStage("pick");
    }
  }

  const toShare = useCallback(() => setStage("share"), []);
  const again = () => { runId.current++; setWrapped(null); setNotice(null); setNote(null); setStage("pick"); };

  return (
    // The column is an inner div: "Ecran complet" sets `html.fit main { max-width: none }`.
    <main className="min-h-dvh bg-ink">
      <div className="wrapped-col mx-auto min-h-dvh w-full max-w-[420px]">
      {stage === "pick" && (
        <SetPicker lineup={lineup} error={error} onGo={go} />
      )}

      {stage === "generating" && (
        <section className="flex min-h-dvh flex-col justify-center gap-6 px-6" aria-live="polite">
          <p className="font-display text-[36px] font-bold leading-tight">Îți facem Wrapped-ul</p>
          <div className="h-3 w-full overflow-hidden rounded-full bg-line" role="progressbar"
            aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(progress * 100)}>
            <div className="h-full rounded-full bg-hi transition-[width] duration-500 motion-reduce:transition-none"
              style={{ width: `${Math.round(Math.max(0.05, Math.min(1, progress)) * 100)}%` }} />
          </div>
          <ul className="flex flex-col gap-2 text-[22px]">
            {LINES.slice(0, line + 1).map((l, i) => (
              <li key={l} className={`pop-in ${i === line ? "text-white" : "text-mute"}`}>{l}</li>
            ))}
          </ul>
        </section>
      )}

      {stage === "stories" && wrapped && (
        <>
          {notice && <p role="alert" className="bg-panel px-5 py-3 text-[18px]">{notice}</p>}
          <StoryDeck slides={wrapped.slides} nickname={wrapped.nickname} note={note} onDone={toShare} />
        </>
      )}

      {stage === "share" && wrapped && (
        <>
          {notice && <p role="alert" className="bg-panel px-5 py-3 text-[18px]">{notice}</p>}
          <ShareBar wrapped={wrapped} note={note} onAgain={again} />
        </>
      )}
      </div>
    </main>
  );
}
