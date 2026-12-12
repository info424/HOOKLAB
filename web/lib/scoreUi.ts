// v2 scoring UI helpers (labels and formatting only, no API calls).
import type { CaptionCriterion } from "./types";

export const EVIDENCE: Record<CaptionCriterion["evidence"], string> = {
  indirect: "dovadă indirectă",
  weak: "dovadă slabă",
  assumption: "presupunere a noastră",
};

export const CAPTION_MAX = 120;

// Typographic minus for negative deltas ("−3"), plus sign for positive ones.
export function signed(n: number): string {
  return n > 0 ? `+${n}` : n < 0 ? `−${Math.abs(n)}` : "0";
}

export function errText(e: unknown): string {
  return e instanceof Error && e.message ? e.message : "Ceva nu a mers. Încearcă din nou.";
}
