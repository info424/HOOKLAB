// Fallback until Daniel's backend emits English labels (requested). Unknown labels pass through.
const LABELS: Record<string, string> = {
  "Refren": "Chorus",
  "Drop": "Drop",
  "Vers puternic": "Strong verse",
};
export const hookLabel = (l: string) => LABELS[l] ?? l;

export const STYLE_NAME: Record<string, string> = { lyric: "Lyric", punch: "Punch", pov: "POV" };
