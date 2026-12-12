// lib/types.ts (David) = app/models.py (Daniel). Same names, same format.
// Copied EXACTLY from the contract (CONTRACT.md). Do not rename fields.

export type Hook = {
  hook_id: string;      // "h1" | "h2" | "h3", h1 = best
  start_sec: number;    // seconds, 2 decimals
  end_sec: number;      // end_sec - start_sec between 8 and 15
  score: number;        // integer 0–100
  label: string;        // "Refren" | "Drop" | "Vers puternic"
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
  video?: TrackVideo | null;  // v2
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
  caption_analysis?: CaptionAnalysis;  // v2
  score_default?: number;              // v2: score under the default model (delta badge)
  video_segment_id?: string;           // v2: "v1" | "v2" | "v3"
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
  wrapped_id?: string;  // Wrapped jobs only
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
  model?: ModelInfo;    // v2
};

export type ApiError = { error: { code: string; message: string } };

// ---- v2 additions (CONTRACT.md "v2 additions"). All optional on the v1 types. ----

export type CaptionCriterion = {
  key: "curiosity" | "emotion" | "address" | "brevity" | "fit";
  label: string;
  points: number;
  max: number;          // default 6/4/3/4/3, always sums to 20
  evidence: "indirect" | "weak" | "assumption";
};

export type CaptionAnalysis = {
  criteria: CaptionCriterion[];  // sum(points) == score_breakdown.caption
  reason: string;
  source: "ai" | "rules";        // "rules" -> show "scor euristic"
  edited: boolean;
};

export type SegmentBreakdown = {
  motion: number;   // max 35
  change: number;   // max 25
  quality: number;  // max 20
  opening: number;  // max 20
};

export type VideoSegment = {
  segment_id: string;   // "v1" | "v2" | "v3", pairs with h1/h2/h3
  start_sec: number;
  end_sec: number;      // 5–15 s long
  score: number;        // == sum(breakdown)
  label: string;
  reason: string;
  breakdown: SegmentBreakdown;
};

export type TrackVideo = {
  video_url: string;
  duration_sec: number;
  filmstrip_url: string;     // horizontal jpg sprite
  filmstrip_frames: number;
  activity: number[];        // EXACTLY 400 values in [0, 1]
  segments: VideoSegment[];  // EXACTLY 3, always ordered v1, v2, v3 (stable ids; v1 = best at proposal,
                             // never re-sorted after a drag, so v1 stays paired with h1 and regions keep identity)
};

export type ModelInfo = {
  kind: "default" | "adapted";
  n_videos: number;
  confidence: number;   // 0–1
  changes: string[];    // Romanian sentences
  sample: boolean;      // true = made-up sample data
};

export type SegmentEdit = { segment_id: string; start_sec: number; end_sec: number };

// ---- v2 T: hidden AI test panel (key A). GET /api/ai and POST /api/ai/test ----
export type AiSide = { points: number; criteria: CaptionCriterion[]; reason: string };

export type AiStatus = {
  provider: "gemini" | "claude" | "template";
  model: string | null;
  scoring: "ai" | "rules";      // who scores captions on this server right now
  last: { ok: boolean; latency_ms: number | null; message: string } | null;
};

export type AiTestResult = {
  ok: boolean;                  // true = the AI answered with a valid score
  provider: AiStatus["provider"];
  model: string | null;
  caption: string;
  latency_ms: number | null;
  ai: AiSide | null;
  rules: AiSide;                // the rules score for the same text, always present
  message: string;
};

// ---- Beach Please Wrapped (CONTRACT.md "Beach Please Wrapped") ----
export type FestivalSet = {
  set_id: string;        // "d1-main-1"
  day: string;           // "Vineri" | "Sâmbătă" | "Duminică"
  stage: string;         // "Main Stage" | "Beach Stage" | "Arena"
  artist: string;        // text only; no artist photos in the UI
  start: string;         // "23:30"
  end: string;           // "01:00" (may run past midnight)
  duration_min: number;
};
export type Lineup = { festival: string; edition: string; sets: FestivalSet[] };

export type WrappedRequest = {
  nickname: string;      // 2–20 chars, no email / phone
  set_ids: string[];     // min 3, max 12
  track_id: string;      // "demo"
  hook_id?: string;      // defaults to the winning hook (h1)
};

export type WrappedStats = {
  sets_seen: number; nights: number;
  minutes_live: number;  // sum of durations
  top_stage: string; latest_end: string; top_day: string;
};

export type WrappedSlide = {
  kind: "count" | "hours" | "stage" | "persona";
  big: string; line: string;
  color: string;         // hex, slide background
};

export type Wrapped = {
  wrapped_id: string;    // "w_3f9a1c" or "demo"
  nickname: string;
  stats: WrappedStats;
  persona: { name: string; line: string };
  slides: WrappedSlide[];                     // EXACTLY 4
  video_url: string;     // mp4 720x1280, 15 s, H.264 + AAC, audio from the hook
  thumb_url: string;     // jpg 360x640
  duration_sec: number;
  share_text: string;
  hashtags: string[];    // no "#", max 5
  hook: { track_id: string; hook_id: string; start_sec: number; end_sec: number };
  ai_label: string;      // "Generat cu AI · HOOKLAB"
};
