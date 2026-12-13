"use client";
import { useLayoutEffect, useRef, useState } from "react";
import Link from "next/link";
import type { ModelInfo, Results } from "@/lib/types";
import { STYLE_NAME } from "@/lib/labels";
import { copyText, downloadFile } from "@/lib/download";
import { calm, riseFromCard } from "@/lib/motion";
import ScoreDelta from "./ScoreDelta";
import ModelBadge from "./ModelBadge";
import CaptionEditor from "./CaptionEditor";
import CaptionCriteria from "./CaptionCriteria";
import CountUp from "./CountUp";

const PARTS = [["hook", "Hook", 30], ["length", "Durată", 25], ["cut_density", "Ritm", 25], ["caption", "Text", 20]] as const;

export default function WinnerPanel({ results, onResults }: {
  results: Results;
  model?: ModelInfo | null;             // v2: unused; the badge shows results.model (what the scores used)
  onResults?: (r: Results) => void;     // v2: caption edit replaces the results
}) {
  const w = results.variants.find((v) => v.variant_id === results.winner_variant_id) ?? results.variants[0];
  const s = results.summary;
  const [copied, setCopied] = useState(false);
  const [saving, setSaving] = useState(false);
  const [failedUrl, setFailedUrl] = useState<string | null>(null);
  const video = useRef<HTMLVideoElement>(null);
  const winnerId = w?.variant_id;

  // Click 5, the one orchestrated moment: the winning clip rises out of its card in the grid into
  // this panel, the score lands, the bars fill, the 3 numbers follow (fx-* in globals.css).
  useLayoutEffect(() => {
    const v = video.current;
    if (!v || !winnerId || calm()) return;
    const card = document.querySelector<HTMLElement>(`button[aria-label="Redă ${CSS.escape(winnerId)}"]`);
    const anim = riseFromCard(v, card);
    return () => anim.cancel();
  }, [winnerId]);

  if (!w) return null;

  const postText = `${w.post_text} ${w.hashtags.map((h) => "#" + h).join(" ")}`;
  const copy = async () => { if (await copyText(postText)) { setCopied(true); setTimeout(() => setCopied(false), 2000); } };
  const download = async () => {
    setSaving(true); setFailedUrl(null);
    if (!(await downloadFile(w.video_url, `hooklab-${w.variant_id}.mp4`))) setFailedUrl(w.video_url);
    setSaving(false);
  };

  return (
    <section id="winner" className="scroll-mt-4 mb-8 grid gap-6 rounded-2xl bg-panel p-4 sm:p-6
      grid-cols-1 md:grid-cols-[minmax(0,1fr)_minmax(0,2fr)] xl:grid-cols-[minmax(0,1fr)_minmax(0,3fr)]">
      <div className="relative mx-auto w-full max-w-sm self-start">
        <video ref={video} key={w.video_url} src={w.video_url} poster={w.thumb_url} controls playsInline
               className="block aspect-[9/16] w-full max-h-[70dvh] rounded-xl bg-black object-cover" />
        {/* one light sweep crowns the winner (video-shotcraft "light-play-moves") */}
        <span key={w.variant_id} aria-hidden className="pointer-events-none absolute inset-0 overflow-hidden rounded-xl">
          <span className="fx-sheen absolute inset-0" />
        </span>
      </div>
      <div className="fx-col flex flex-col">
        <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
          <p className="text-xl text-mute">Varianta câștigătoare · {w.hook_id} · {STYLE_NAME[w.style] ?? w.style}</p>
          {/* the model these results were scored with, never the global one (it may differ until a rescore) */}
          <ModelBadge model={results.model} />
        </div>
        <div className="flex flex-wrap items-end gap-x-4 gap-y-1">
          {/* the score slams down and sends out one ring (video-shotcraft "slam-entrance-moves") */}
          <div className="fx-impact relative">
            <p className="fx-slam font-display text-[clamp(4rem,8vw,8rem)] font-bold leading-none text-hi">
              {w.score}<span className="text-[0.35em] text-mute"> /100</span>
            </p>
          </div>
          <ScoreDelta score={w.score} scoreDefault={w.score_default} className="mb-2 text-lg" />
        </div>
        <p className="text-base text-mute">Scor euristic explicabil, nu o predicție de vizualizări.</p>
        <p className="mt-3 text-[clamp(1.15rem,1.6vw,1.7rem)] leading-snug">{results.explanation}</p>

        <div className="fx-bars mt-5 space-y-2">
          {PARTS.map(([k, label, max]) => (
            <div key={k} className="flex items-center gap-3 text-xl">
              <span className="w-24 shrink-0">{label}</span>
              <div className="h-5 flex-1 overflow-hidden rounded-full bg-line">
                <div className="fx-fill h-5 rounded-full bg-hi" style={{ width: `${Math.min(100, (w.score_breakdown[k] / max) * 100)}%` }} />
              </div>
              <span className="w-16 shrink-0 text-right tabular-nums">{w.score_breakdown[k]}/{max}</span>
            </div>
          ))}
        </div>

        <div className="fx-stats mt-6 grid grid-cols-3 gap-3 text-center">
          <Stat value={String(s.variants_generated)} label="variante" />
          <Stat value={`${Math.round(s.generation_sec)} s`} label="generare" />
          <Stat value={`~${s.manual_hours_saved.toLocaleString("ro-RO")} h`} label="montaj economisit (estimare)" />
        </div>

        <div className="mt-6 flex flex-wrap gap-3">
          <button onClick={download} disabled={saving}
            className="rounded-full bg-hi px-7 py-3 text-xl font-bold uppercase tracking-wide text-black hover:brightness-110 disabled:opacity-60">
            {saving ? "Descarc…" : "Descarcă varianta"}
          </button>
          <button onClick={copy} className="rounded-full bg-line px-7 py-3 text-xl font-semibold hover:bg-[#333]">
            {copied ? "Copiat ✓" : "Copiază textul postării"}
          </button>
        </div>
        {/* Beach Please Wrapped entry: secondary, not yellow */}
        <Link href={`/wrapped?track=${encodeURIComponent(results.track_id)}&hook=${encodeURIComponent(w.hook_id)}`}
          className="mt-3 self-start rounded-xl border-2 border-line px-5 py-3 text-xl hover:border-[#555]">
          Trimite hook-ul la fani → Beach, Please! Wrapped
        </Link>
        {failedUrl === w.video_url && (
          <p role="alert" className="mt-3 text-lg">
            Descărcarea nu a mers.{" "}
            <a href={w.video_url} target="_blank" rel="noopener" className="text-hi underline">Deschide clipul</a> și salvează-l de acolo.
          </p>
        )}
        <p className="mt-3 text-lg text-mute break-words">{postText}</p>

        {/* v2: caption text, editor and the caption rubric (below the v1 content so the fold stays the same) */}
        <div className="mt-4 rounded-xl bg-ink p-3">
          <p className="text-lg leading-snug break-words">Text pe clip: „{w.caption}”</p>
          {onResults && <div className="mt-2"><CaptionEditor trackId={results.track_id} v={w} onResults={onResults} /></div>}
          {w.caption_analysis && <div className="mt-3"><CaptionCriteria a={w.caption_analysis} /></div>}
        </div>
      </div>
    </section>
  );
}

function Stat({ value, label }: { value: string; label: string }) {
  return (
    <div className="rounded-xl bg-ink p-3">
      <p className="font-display text-[clamp(2rem,3.6vw,3.6rem)] font-bold leading-none tabular-nums normal-case"><CountUp text={value} delay={350} /></p>
      <p className="mt-1 text-base sm:text-lg text-mute">{label}</p>
    </div>
  );
}
