"use client";
// v2 T: hidden panel for the team (key A, no button in the header). Checks the AI connection on the server:
// one live scoring call for a short text, shown next to the rules score for the same text.
import { useEffect, useRef, useState } from "react";
import * as api from "@/lib/api";
import type { AiSide, AiStatus, AiTestResult, CaptionAnalysis } from "@/lib/types";
import CaptionCriteria from "@/components/CaptionCriteria";

const DEFAULT_TEXT = "Când intră refrenul la 3 dimineața";
const MAX = 120;
const PROVIDER: Record<AiStatus["provider"], string> = { gemini: "Gemini", claude: "Claude", template: "fără AI" };

const asAnalysis = (s: AiSide, source: "ai" | "rules"): CaptionAnalysis =>
  ({ criteria: s.criteria, reason: s.reason, source, edited: false });
const seconds = (ms: number) => (ms / 1000).toLocaleString("ro-RO", { maximumFractionDigits: 1 });

export default function AiTestPanel({ onClose }: { onClose: () => void }) {
  const [status, setStatus] = useState<AiStatus | null>(null);
  const [text, setText] = useState(DEFAULT_TEXT);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<AiTestResult | null>(null);
  const [error, setError] = useState("");
  const input = useRef<HTMLInputElement>(null);
  const close = useRef(onClose);
  const run = useRef(0);   // ignore answers that arrive after the panel closed or a newer test started
  useEffect(() => { close.current = onClose; });

  useEffect(() => {
    let alive = true;
    api.getAiStatus().then((s) => { if (alive) setStatus(s); })
      .catch((e: Error) => { if (alive) setError(e.message); });
    input.current?.focus();
    return () => { alive = false; run.current = -1; };   // -1: any answer still in flight is ignored
  }, []);

  // Capture phase on window runs before the page's own shortcuts: Escape closes the panel, A closes it
  // unless the user is typing, and the other single-key shortcuts (D, G, N, 1-3, L, P, F) are blocked.
  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      const typing = !!(e.target as HTMLElement).closest("input, textarea");
      if (e.key === "Escape" || (!typing && (e.key === "a" || e.key === "A"))) { e.preventDefault(); close.current(); }
      if (e.key.length === 1 || e.key === "Escape") e.stopPropagation();
    };
    window.addEventListener("keydown", h, true);
    return () => window.removeEventListener("keydown", h, true);
  }, []);

  const clean = text.trim();
  async function test() {
    if (busy || !clean) return;
    const id = ++run.current;
    setBusy(true); setError("");
    try {
      const r = await api.runAiTest(clean);
      if (id !== run.current) return;
      setResult(r);
      api.getAiStatus().then((s) => { if (id === run.current) setStatus(s); }).catch(() => {});
    } catch (e) {
      if (id === run.current) setError(e instanceof Error ? e.message : "Testul a eșuat.");
    } finally {
      if (id === run.current) setBusy(false);
    }
  }

  return (
    <div role="dialog" aria-modal="true" aria-labelledby="ai-title"
      className="fixed inset-0 z-50 overflow-y-auto bg-ink px-4 py-6 sm:px-10 sm:py-8">
      <div className="mx-auto max-w-[min(100%,70rem)]">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 id="ai-title" className="font-display text-[clamp(1.8rem,3vw,3rem)] font-bold leading-tight">
              Test conexiune <span className="text-hi">AI</span>
            </h2>
            <p className="mt-1 text-lg text-mute">Panou ascuns, pentru echipă. Se deschide și se închide cu tasta <kbd>A</kbd>.</p>
          </div>
          <button onClick={onClose} className="whitespace-nowrap rounded-xl bg-line px-4 py-2 text-lg hover:bg-[#3a3a3a]">
            Închide <kbd>Esc</kbd>
          </button>
        </div>

        <section className="mt-6 rounded-2xl bg-panel p-4 text-xl sm:p-6">
          {!status && !error && <p className="text-mute">Verific serverul…</p>}
          {status && (
            <ul className="space-y-1">
              <li>Furnizor pe server: <strong>{PROVIDER[status.provider]}</strong>{status.model && <> · model <strong>{status.model}</strong></>}</li>
              <li>
                Scorul textelor vine din:{" "}
                <strong className={status.scoring === "ai" ? "text-hi" : ""}>{status.scoring === "ai" ? "AI" : "reguli (scor euristic)"}</strong>
              </li>
              {status.last && (
                <li className="text-mute">
                  Ultimul test: {status.last.ok ? "reușit" : "nereușit"}
                  {status.last.latency_ms != null && <>, {seconds(status.last.latency_ms)} s</>}
                </li>
              )}
            </ul>
          )}
        </section>

        <section className="mt-4 rounded-2xl bg-panel p-4 sm:p-6">
          <label htmlFor="ai-text" className="block text-xl font-bold">Text de test</label>
          <div className="mt-2 flex flex-wrap gap-3">
            <input id="ai-text" ref={input} value={text} maxLength={MAX} disabled={busy}
              onChange={(e) => setText(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter") test(); }}
              className="min-w-0 flex-1 rounded-xl border-2 border-line bg-ink px-4 py-3 text-xl outline-none focus:border-hi" />
            <button onClick={test} disabled={busy || !clean}
              className="whitespace-nowrap rounded-xl bg-hi px-5 py-3 text-xl font-bold text-black hover:brightness-110 disabled:opacity-50">
              {busy ? "Se testează…" : "Testează acum"}
            </button>
          </div>
          <p className="mt-2 text-lg text-mute">
            Un singur apel real către AI, fără cache. Nu schimbă nicio piesă și niciun scor din aplicație.
          </p>
          {error && <p role="alert" className="mt-3 rounded-xl border-2 border-red-500 px-4 py-2 text-lg">{error}</p>}
        </section>

        {result && (
          <section className="mt-4 rounded-2xl bg-panel p-4 sm:p-6">
            <p className={`text-2xl font-bold ${result.ok ? "text-hi" : ""}`}>
              {result.ok ? "AI-ul a răspuns" : "AI-ul nu a răspuns"}
              {result.latency_ms != null && <span className="font-normal text-white"> în {seconds(result.latency_ms)} s</span>}
            </p>
            <p className="mt-1 text-lg text-mute">{result.message}</p>
            <p className="mt-3 text-xl">„{result.caption}”</p>
            <div className="mt-4 grid gap-6 md:grid-cols-2">
              <div>
                <h3 className="text-xl font-bold">Scor AI: {result.ai ? `${result.ai.points}/20` : "–"}</h3>
                {result.ai
                  ? <div className="mt-2"><CaptionCriteria a={asAnalysis(result.ai, "ai")} /></div>
                  : <p className="mt-2 text-lg text-mute">Fără scor AI pentru acest test.</p>}
              </div>
              <div>
                <h3 className="text-xl font-bold">Scor euristic (reguli): {result.rules.points}/20</h3>
                <div className="mt-2"><CaptionCriteria a={asAnalysis(result.rules, "rules")} /></div>
              </div>
            </div>
          </section>
        )}
      </div>
    </div>
  );
}
