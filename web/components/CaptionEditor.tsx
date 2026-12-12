"use client";
import { useEffect, useRef, useState } from "react";
import type { Results, Variant } from "@/lib/types";
import * as api from "@/lib/api";
import { CAPTION_MAX, errText, signed } from "@/lib/scoreUi";

// Pencil button -> inline editor for the on-clip caption. One request per "Recalculează", never per keystroke.
export default function CaptionEditor({ trackId, v, onResults, label = "Editează textul" }:
  { trackId: string; v: Variant; onResults: (r: Results) => void; label?: string }) {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState(v.caption);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [change, setChange] = useState<{ id: string; from: number; to: number } | null>(null);
  const area = useRef<HTMLTextAreaElement>(null);
  const hideTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => { if (open) { area.current?.focus(); area.current?.select(); } }, [open]);  // typing replaces the old text
  useEffect(() => () => { if (hideTimer.current) clearTimeout(hideTimer.current); }, []);

  const clean = text.trim();
  const valid = clean.length >= 1 && clean.length <= CAPTION_MAX;

  const start = () => { setText(v.caption); setError(null); setOpen(true); };
  const cancel = () => { if (!saving) { setOpen(false); setError(null); } };

  const submit = async () => {
    if (!valid || saving) return;
    const id = v.variant_id, from = v.score;
    setSaving(true); setError(null);
    try {
      const r = await api.editCaption(trackId, id, clean);
      const after = r.variants.find((x) => x.variant_id === id);
      onResults(r);
      setOpen(false);
      if (after) {
        setChange({ id, from, to: after.score });
        if (hideTimer.current) clearTimeout(hideTimer.current);
        hideTimer.current = setTimeout(() => setChange(null), 6000);
      }
    } catch (e) {
      setError(errText(e));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="text-base">
      {!open && (
        <button onClick={start} className="rounded-lg bg-line px-3 py-1 hover:bg-[#3a3a3a]" aria-label={`${label}: ${v.variant_id}`}>
          ✎ {label}
        </button>
      )}
      {open && (
        <div className="space-y-2">
          <textarea ref={area} value={text} maxLength={CAPTION_MAX} rows={2} disabled={saving}
            onChange={(e) => setText(e.target.value.replace(/\n/g, " "))}
            onKeyDown={(e) => {
              if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); cancel(); }
              else if (e.key === "Enter") { e.preventDefault(); submit(); }
            }}
            aria-label="Textul de pe clip"
            className="w-full resize-none rounded-lg border border-line bg-ink p-2 text-lg leading-snug text-white focus:border-hi" />
          <div className="flex flex-wrap items-center gap-2">
            <button onClick={submit} disabled={!valid || saving}
              className="inline-flex items-center gap-2 rounded-lg bg-hi px-3 py-1 font-bold text-black disabled:opacity-50">
              {saving && <span className="size-4 animate-spin rounded-full border-2 border-black border-t-transparent" aria-hidden />}
              {saving ? "Recalculez…" : "Recalculează"}
            </button>
            <button onClick={cancel} disabled={saving} className="rounded-lg bg-line px-3 py-1 disabled:opacity-50">Renunță</button>
            <span className={`ml-auto tabular-nums ${clean.length > CAPTION_MAX || clean.length === 0 ? "text-red-400" : "text-mute"}`}>
              {clean.length}/{CAPTION_MAX}
            </span>
          </div>
          {saving && <p className="text-mute" aria-live="polite">Rescriu clipul cu textul nou…</p>}
        </div>
      )}
      {error && <p role="alert" className="mt-2 rounded-lg bg-red-700 px-3 py-1">{error}</p>}
      {change && !open && (
        <p aria-live="polite" className="mt-2">
          Scor {change.id}: {change.from} → <b className="text-hi">{change.to}</b>{" "}
          <span className="tabular-nums">({signed(change.to - change.from)})</span>
        </p>
      )}
    </div>
  );
}
