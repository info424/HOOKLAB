// lib/types.ts (David) = app/models.py (Daniel). Same names, same format.
// Copied EXACTLY from the contract (CONTRACT.md). Do not rename fields.

export type Hook = {
  hook_id: string;      // "h1" | "h2" | "h3", h1 = best
  start_sec: number;    // seconds, 2 decimals
  end_sec: number;      // end_sec - start_sec between 8 and 15
  score: number;        // integer 0–100
  label: string;        // "Refren" | "Drop" | "Vers puternic" (EN requested from Daniel)
  reason: string;       // one sentence
};

export type Track = {
  track_id: string;     // "t_8f3a1c" or "demo"
  title: string;
  duration_sec: number;
  bpm: number;
  audio_url: string;    // absolute URL to mp3
  waveform: number[];   // EXACTLY 400 values between 0 and 1
  hooks: Hook[];        // EXACTLY 3, sorted by score desc
};

export type VariantStyle = "lyric" | "punch" | "pov";

export type ScoreBreakdown = {
  hook: number;         // max 30
  length: number;       // max 25
  cut_density: number;  // max 25
  caption: number;      // max 20
};

export type Variant = {
  variant_id: string;   // "h1-punch"
  hook_id: string;
  style: VariantStyle;
  video_url: string;    // mp4 720x1280, H.264 + AAC, audio starts at the hook
  thumb_url: string;    // jpg 360x640
  duration_sec: number;
  caption: string;
  post_text: string;
  hashtags: string[];   // without "#", max 5
  score: number;        // sum of score_breakdown, 0–100
  score_breakdown: ScoreBreakdown;
  reason: string;
};

export type Job = {
  job_id: string;
  track_id: string;
  status: "queued" | "running" | "done" | "failed";
  progress: number;     // 0–1
  done: number;
  total: number;        // 9 = 3 hooks x 3 styles
  variants: Variant[];  // finished so far, in completion order
  error: string | null;
};

export type Results = {
  track_id: string;
  winner_variant_id: string;
  variants: Variant[];  // ALL, sorted by score desc
  summary: {
    variants_generated: number;
    best_score: number;
    avg_score: number;
    generation_sec: number;
    manual_hours_saved: number;
  };
  explanation: string;
};

export type ApiError = { error: { code: string; message: string } };
