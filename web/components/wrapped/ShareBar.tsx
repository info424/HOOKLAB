"use client";
// Beach Please Wrapped, step 4: the 15 s vertical video + share actions. QR only on wide (stage) screens.
import { useState, useSyncExternalStore } from "react";
import { QRCodeSVG } from "qrcode.react";
import type { Wrapped } from "@/lib/types";
import { copyText, downloadFile } from "@/lib/download";

const noop = () => () => {};
const useOrigin = () => useSyncExternalStore(noop, () => window.location.origin, () => "");

export default function ShareBar({ wrapped, note, onAgain }: {
  wrapped: Wrapped;
  note?: string | null;
  onAgain: () => void;
}) {
  const [copy, setCopy] = useState<"idle" | "ok" | "fail">("idle");
  const [saving, setSaving] = useState(false);
  const [saveFailed, setSaveFailed] = useState(false);
  // <a download> is ignored cross-origin (Vercel page -> Railway video): fetch it as a blob (lib/download).
  const onDownload = async () => {
    setSaving(true); setSaveFailed(false);
    if (!(await downloadFile(wrapped.video_url, `beach-please-wrapped-${wrapped.wrapped_id}.mp4`))) setSaveFailed(true);
    setSaving(false);
  };
  const origin = useOrigin();
  const text = `${wrapped.share_text} ${wrapped.hashtags.map((h) => "#" + h).join(" ")}`.trim();

  const onCopy = async () => {
    const ok = await copyText(text);
    setCopy(ok ? "ok" : "fail");
    if (ok) setTimeout(() => setCopy("idle"), 2000);
  };

  return (
    <div className="flex flex-col gap-4 px-5 pb-10 pt-6">
      <div className="flex items-center justify-between gap-3">
        <p className="text-[18px] text-mute">Beach, Please! Wrapped · @{wrapped.nickname}</p>
        {note && <span className="shrink-0 rounded-md border border-line px-2 py-0.5 text-[18px] text-mute">{note}</span>}
      </div>

      <video key={wrapped.video_url} src={wrapped.video_url} poster={wrapped.thumb_url}
        autoPlay controls playsInline
        className="mx-auto aspect-[9/16] max-h-[62dvh] w-full rounded-2xl bg-black object-cover" />
      <p className="text-[18px] font-semibold">{wrapped.ai_label}</p>

      <div>
        <p className="font-display text-[34px] font-bold leading-tight">{wrapped.persona.name}</p>
        <p className="mt-1 text-[20px] leading-snug">{wrapped.persona.line}</p>
      </div>

      <button type="button" onClick={onDownload} disabled={saving}
        className="rounded-2xl bg-hi px-6 py-4 text-center text-[22px] font-bold text-black hover:brightness-110 disabled:opacity-70">
        {saving ? "Se descarcă…" : "Descarcă video"}
      </button>
      {saveFailed && (
        <p role="alert" className="-mt-2 text-[18px] text-[#ff8a7a]">
          Nu am putut descărca. <a href={wrapped.video_url} target="_blank" rel="noopener" className="underline">Deschide video-ul</a> și salvează-l din meniu.
        </p>
      )}
      <p className="-mt-2 text-[18px] text-mute">Postează-l cu sunetul oficial.</p>

      <button type="button" onClick={onCopy}
        className="rounded-2xl bg-line px-6 py-4 text-[20px] font-semibold hover:bg-[#3a3a3a]">
        {copy === "ok" ? "Copiat!" : "Copiază textul"}
      </button>
      {copy === "fail" && (
        <p role="alert" className="text-[18px] text-[#ff8a7a]">Nu am putut copia. Selectează textul de mai jos și copiază-l manual.</p>
      )}
      <p className="select-all break-words rounded-xl bg-panel p-3 text-[18px] text-mute">{text}</p>

      <button type="button" onClick={onAgain}
        className="rounded-2xl border-2 border-line px-6 py-4 text-[20px] font-semibold hover:border-[#555]">
        Fă altul
      </button>

      {/* Wide screens only (stage laptop): fans scan this. In-flow at md, pinned beside the column from lg. */}
      {origin && (
        <figure className="mt-4 hidden flex-col items-center gap-2 md:flex lg:fixed lg:bottom-8 lg:right-8 lg:mt-0">
          <div className="rounded-xl bg-white p-3">
            <QRCodeSVG value={`${origin}/wrapped`} size={160} marginSize={2} bgColor="#ffffff" fgColor="#000000" />
          </div>
          <figcaption className="text-[20px] font-semibold">Fă-ți și tu Wrapped-ul</figcaption>
        </figure>
      )}
    </div>
  );
}
