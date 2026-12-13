"use client";
// ONE screen, three states: upload -> hooks -> variants. No routing, no state library.
import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";
import type { Track, Job, Results, ModelInfo } from "@/lib/types";
import * as api from "@/lib/api";
import { fitMode } from "@/lib/fitMode"; // v2 H
import UploadPanel from "@/components/UploadPanel";
import HookWaveform, { type HookWaveformHandle } from "@/components/HookWaveform";
import VideoTimeline from "@/components/VideoTimeline";
import VariantGrid from "@/components/VariantGrid";
import WinnerPanel from "@/components/WinnerPanel";
import VariantCarousel from "@/components/VariantCarousel";
import { calm } from "@/lib/motion";
import DataUploadCard from "@/components/DataUploadCard";
import FeedbackLoop from "@/components/FeedbackLoop"; // v2 F
import VideoDashboard from "@/components/VideoDashboard"; // v2 G
import AiTestPanel from "@/components/AiTestPanel"; // v2 T

type Stage = "upload" | "hooks" | "variants";

const MAX_UPLOAD = 20 * 1024 * 1024;  // same limit as the backend
const MAX_POLL_FAILS = 30;            // consecutive failed polls (at least 30 s) before giving up

export default function Home() {
  const [stage, setStage] = useState<Stage>("upload");
  const [track, setTrack] = useState<Track | null>(null);
  const [job, setJob] = useState<Job | null>(null);
  const [results, setResults] = useState<Results | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const pollId = useRef(0);                 // ignores poll responses that arrive after stopPoll
  const runId = useRef(0);                  // ignores responses that arrive after "New track"
  const wave = useRef<HookWaveformHandle>(null);
  const [loopOpen, setLoopOpen] = useState(false); // v2 F
  const [dashOpen, setDashOpen] = useState(false); // v2 G
  const [aiOpen, setAiOpen] = useState(false); // v2 T
  const [view, setView] = useState<"ring" | "grid">("ring"); // how the 9 finished clips are shown

  const stopPoll = () => { pollId.current++; if (timer.current) clearTimeout(timer.current); timer.current = null; };

  // Stage swaps that have no exit of their own (upload <-> hooks, "Piesă nouă") crossfade through
  // the View Transitions API where the browser has it; elsewhere (and under reduced motion) it is
  // the instant cut of before. The Generate flow keeps its own orchestrated exit instead.
  const swap = useCallback((fn: () => void) => {
    const d = document as Document & { startViewTransition?: (cb: () => void) => unknown };
    if (!calm() && typeof d.startViewTransition === "function") d.startViewTransition(fn);
    else fn();
  }, []);

  async function run(fn: (id: number) => Promise<void>) {
    const id = runId.current;
    setBusy(true); setError(null);
    try { await fn(id); } catch (e) { if (id === runId.current) setError((e as Error).message); }
    finally { if (id === runId.current) setBusy(false); }
  }

  // Results can briefly 409 NOT_READY right after the job flips to done: retry a few times.
  async function loadResults(trackId: string, id: number) {
    for (let i = 0; i < 5; i++) {
      try { const r = await api.getResults(trackId); if (id === runId.current) setResults(r); return; }
      catch (e) { if (i === 4) throw e; await new Promise((res) => setTimeout(res, 600)); }
    }
  }

  // Backend job.error may be "CODE: english detail". Users see Romanian.
  const failText = (raw: string | null) => {
    if (raw) console.warn("job failed:", raw);
    return "Generarea a eșuat. Încearcă din nou sau folosește piesa demo.";
  };

  const onUpload = (f: File, notes: string) => run(async (id) => {
    if (f.size > MAX_UPLOAD) throw new Error("Fișierul are peste 20 MB.");
    const t = await api.uploadTrack(f, f.name.replace(/\.[^.]+$/, ""), notes);
    if (id === runId.current) swap(() => { setTrack(t); setStage("hooks"); });
  });
  const onDemo = () => {
    if (stage !== "upload") { runId.current++; stopPoll(); wave.current?.stop(); setJob(null); setResults(null); }
    return loadDemo();
  };
  const loadDemo = () => run(async (id) => {
    const t = await api.getTrack("demo");
    if (id === runId.current) swap(() => { setTrack(t); setStage("hooks"); });
  });
  const failed = job?.status === "failed";
  const onGenerate = () => run(async (id) => {
    if (!track) return;
    wave.current?.stop();
    stopPoll();
    const j = await api.startVariants(track.track_id);
    if (id !== runId.current) return;
    setJob(j); setResults(null); setStage("variants");
    if (j.status === "done") await loadResults(j.track_id, id);
    else if (j.status === "failed") setError(failText(j.error));
    else poll(j.job_id, id);
  });

  // One request at a time: the next poll is scheduled only after the previous one answered.
  function poll(jobId: string, id: number) {
    stopPoll();
    const mine = pollId.current;
    let fails = 0;
    const next = () => { timer.current = setTimeout(tick, 1000); };
    const tick = async () => {
      let j: Job;
      try {
        j = await api.getJob(jobId);
        fails = 0;
      } catch (e) {
        if (mine !== pollId.current) return;
        // Jobs live in the server's memory: after a restart the id is gone for good (404).
        const lost = e instanceof api.ApiRequestError && e.status === 404;
        if (!lost && ++fails < MAX_POLL_FAILS) return next();  // a network blip doesn't stop polling
        setJob((prev) => prev && { ...prev, status: "failed" });
        setError(lost ? "Serverul a pierdut generarea. Încearcă din nou sau folosește piesa demo." : (e as Error).message);
        return;
      }
      if (mine !== pollId.current) return;
      setJob(j);
      if (j.status === "failed") setError(failText(j.error));
      else if (j.status !== "done") next();
      else {
        try { await loadResults(j.track_id, id); }
        catch (e) { if (id === runId.current) setError((e as Error).message); }
      }
    };
    next();
  }

  const reset = useCallback(() => {
    runId.current++; stopPoll(); wave.current?.stop();
    swap(() => {
      setStage("upload"); setTrack(null); setJob(null); setResults(null); setError(null); setBusy(false);
    });
  }, [swap]);

  useEffect(() => () => stopPoll(), []);

  // The winner appears on top by itself (click 5): bring it into view when it lands.
  // Only on first arrival: caption edits and model re-scores replace results without scrolling.
  const hasResults = !!results;
  useEffect(() => {
    if (hasResults) document.getElementById("winner")?.scrollIntoView({ behavior: calm() ? "auto" : "smooth", block: "start" });
  }, [hasResults]);

  // ---- v2 scoring (agent D): caption edits and the scoring model ----
  const [model, setModel] = useState<ModelInfo | null>(null);
  const modelLoaded = useRef(false);
  // Replace results after a caption edit or a re-score; ignored if the user moved to another track meanwhile.
  const applyResults = useCallback((r: Results) => {
    setResults((prev) => (prev && prev.track_id === r.track_id ? r : prev));
  }, []);
  // Load the active model once, the first time the model card is on screen.
  useEffect(() => {
    if (stage === "upload" || modelLoaded.current) return;
    modelLoaded.current = true;
    api.getModel().then(setModel).catch(() => { modelLoaded.current = false; });
  }, [stage]);
  // ---- end v2 scoring ----

  // Stage shortcuts for the operator: D demo, 1/2/3 hooks, G generate, N new track, Esc stop audio.
  const keys = useRef({ stage, busy, failed, onDemo, onGenerate, reset });
  useEffect(() => { keys.current = { stage, busy, failed, onDemo, onGenerate, reset }; });
  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement;
      if (e.metaKey || e.ctrlKey || e.altKey || t.closest("input, textarea")) return;
      const k = keys.current;
      if (e.key === "d" && !k.busy && (k.stage === "upload" || k.failed)) k.onDemo();
      else if (["1", "2", "3"].includes(e.key) && k.stage !== "upload") wave.current?.playHook(Number(e.key) - 1);
      else if (e.key === "g" && !k.busy && (k.stage === "hooks" || k.failed)) k.onGenerate();
      else if (e.key === "n" && k.stage !== "upload") k.reset();
      else if (e.key === "Escape") { wave.current?.stop(); document.querySelectorAll("video").forEach((v) => v.pause()); }
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, []);

  // v2 F: L opens the feedback-loop view (FeedbackLoop closes itself on Escape or L).
  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if (e.metaKey || e.ctrlKey || e.altKey || (e.target as HTMLElement).closest("input, textarea")) return;
      if (e.key === "l" || e.key === "L") setLoopOpen(true);
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, []);
  // end v2 F

  // v2 G: P opens the per-video dashboard concept (VideoDashboard closes itself on Escape or P).
  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if (e.metaKey || e.ctrlKey || e.altKey || (e.target as HTMLElement).closest("input, textarea")) return;
      if (e.key === "p" || e.key === "P") setDashOpen(true);
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, []);
  // end v2 G

  // v2 T: A opens the hidden AI test panel (no button in the header; AiTestPanel closes itself on Escape or A).
  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if (e.metaKey || e.ctrlKey || e.altKey || (e.target as HTMLElement).closest("input, textarea")) return;
      if (e.key === "a" || e.key === "A") setAiOpen(true);
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, []);
  // end v2 T

  // v2 H: "Ecran complet" fits the whole app to the screen (html.fit in globals.css; layout.tsx applies the
  // saved choice before first paint) and enters browser full screen. F toggles it. Leaving full screen with
  // Esc keeps the fitted layout.
  const fit = useSyncExternalStore(fitMode.subscribe, fitMode.get, () => false);
  const toggleFit = () => {
    const on = !fit;
    fitMode.set(on);
    if (on && !document.fullscreenElement && document.documentElement.requestFullscreen) {
      document.documentElement.requestFullscreen().catch(() => { /* not allowed here: fitted layout only */ });
    } else if (!on && document.fullscreenElement) {
      document.exitFullscreen?.().catch(() => {});
    }
  };
  const fitRef = useRef(toggleFit);
  useEffect(() => { fitRef.current = toggleFit; });
  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if (e.metaKey || e.ctrlKey || e.altKey || (e.target as HTMLElement).closest("input, textarea")) return;
      if (e.key === "f" || e.key === "F") fitRef.current();
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, []);
  // end v2 H

  return (
    <main className="mx-auto w-full max-w-[min(100%,120rem)] px-4 py-4 sm:px-8 sm:py-6">
      <header className="mb-6 flex items-center justify-between gap-4">
        <button onClick={reset} className="font-display text-[clamp(1.8rem,3vw,3rem)] font-bold tracking-tight">
          HOOK<span className="text-hi">LAB</span>
        </button>
        <div className="flex flex-wrap items-center justify-end gap-x-4 gap-y-2">
          {api.MOCK && <span className="hidden sm:inline rounded-md border border-line px-2 py-1 text-base text-mute whitespace-nowrap">date mock</span>}
          {/* v2 H */}
          <button aria-pressed={fit} onClick={toggleFit}
            className={`whitespace-nowrap rounded-full px-4 py-2 text-lg ${fit ? "bg-hi text-black" : "bg-line hover:bg-[#3a3a3a]"}`}>
            {fit ? <><span className="hidden sm:inline">Ieși din ecran complet</span><span className="sm:hidden">Ecran complet</span></> : "Ecran complet"} <kbd>F</kbd>
          </button>
          {/* end v2 H */}
          {/* v2 F */}
          <button className="whitespace-nowrap rounded-full bg-line px-4 py-2 text-lg hover:bg-[#3a3a3a]" onClick={() => setLoopOpen(true)}>
            Cum învață <kbd>L</kbd>
          </button>
          {/* end v2 F */}
          {/* v2 G */}
          <button className="whitespace-nowrap rounded-full bg-line px-4 py-2 text-lg hover:bg-[#3a3a3a]" onClick={() => setDashOpen(true)}>
            Panou <kbd>P</kbd>
          </button>
          {/* end v2 G */}
          {stage !== "upload" && (
            <button className="fx-fade whitespace-nowrap rounded-full bg-line px-4 py-2 text-lg hover:bg-[#3a3a3a]" onClick={reset}>
              Piesă nouă <kbd>N</kbd>
            </button>
          )}
        </div>
      </header>

      {error && (
        <div role="alert" className="fx-drop mb-4 flex flex-wrap items-center justify-between gap-3 rounded-xl bg-red-700 px-4 py-3 text-xl">
          <span>{error}</span>
          <span className="flex flex-wrap gap-3">
            {job?.status === "done" && !results && (
              <button onClick={() => run((id) => loadResults(job.track_id, id))} disabled={busy}
                className="rounded-lg bg-white/90 px-4 py-1 font-bold text-black">
                Reîncarcă rezultatele
              </button>
            )}
            {failed && track && (
              <button onClick={onGenerate} disabled={busy} className="rounded-lg bg-white/90 px-4 py-1 font-bold text-black">
                Încearcă din nou <kbd className="border-black/40">G</kbd>
              </button>
            )}
            {(stage === "upload" || failed) && track?.track_id !== "demo" && (
              <button onClick={onDemo} disabled={busy} className="rounded-lg bg-white px-4 py-1 font-bold text-black">
                Folosește piesa demo <kbd className="border-black/40">D</kbd>
              </button>
            )}
          </span>
        </div>
      )}

      {stage === "upload" && <UploadPanel busy={busy} onUpload={onUpload} onDemo={onDemo} />}
      {/* v2 E: video timeline */}
      {stage !== "upload" && track && (
        <VideoTimeline track={track} onTrack={setTrack} compact={stage === "variants"} />
      )}
      {stage !== "upload" && track && (
        <HookWaveform ref={wave} track={track} onGenerate={onGenerate} busy={busy} compact={stage === "variants"}
                      hasResults={!!results} />
      )}
      {stage === "variants" && job && (
        <>
          {results && <WinnerPanel results={results} model={model} onResults={applyResults} />}
          {results && (
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <h3 className="font-display text-[clamp(1.8rem,3vw,3rem)] leading-none">
                Toate cele {results.variants.length} variante
              </h3>
              <div role="group" aria-label="Cum arăt variantele" className="flex rounded-full bg-panel p-1">
                {(["ring", "grid"] as const).map((k) => (
                  <button key={k} aria-pressed={view === k} onClick={() => setView(k)}
                    className={`rounded-full px-5 py-2 text-lg font-semibold ${view === k ? "bg-hi text-black" : "text-mute hover:text-white"}`}>
                    {k === "ring" ? "Carusel" : "Grilă"}
                  </button>
                ))}
              </div>
            </div>
          )}
          {results && view === "ring"
            ? <VariantCarousel results={results} />
            : <VariantGrid job={job} results={results} onResults={applyResults} />}
        </>
      )}
      {/* v2 scoring (agent D): model card sits below the grid, out of the 6-click path */}
      {stage !== "upload" && track && (
        <DataUploadCard trackId={results?.track_id ?? null} model={model} onModel={setModel} onResults={applyResults} />
      )}
      {loopOpen && <FeedbackLoop onClose={() => setLoopOpen(false)} /> /* v2 F */}
      {dashOpen && <VideoDashboard onClose={() => setDashOpen(false)} /> /* v2 G */}
      {aiOpen && <AiTestPanel onClose={() => setAiOpen(false)} /> /* v2 T */}
    </main>
  );
}
