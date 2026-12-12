// lib/mock.ts — same shape as the real API. 3 sample clips reused for 9 variants.
import type {
  Track, Job, Results, Variant, VariantStyle, ScoreBreakdown,
  CaptionAnalysis, CaptionCriterion, TrackVideo, VideoSegment, ModelInfo, SegmentEdit, AiStatus, AiTestResult,
} from "./types";

// v2 caption rubric (CONTRACT.md "v2 additions"). Declared first: makeVariants uses it at load time.
const RUBRIC: Omit<CaptionCriterion, "points">[] = [
  { key: "curiosity", label: "Curiozitate cu un detaliu concret", max: 6, evidence: "indirect" },
  { key: "emotion", label: "Încărcătură emoțională", max: 4, evidence: "indirect" },
  { key: "address", label: "Vorbește direct cu privitorul", max: 3, evidence: "weak" },
  { key: "brevity", label: "Scurt și ușor de citit", max: 4, evidence: "indirect" },
  { key: "fit", label: "Se potrivește cu momentul din piesă", max: 3, evidence: "assumption" },
];

const wave = Array.from({ length: 400 }, (_, i) =>
  Math.min(1, 0.25 + 0.5 * Math.abs(Math.sin(i / 17)) + (i > 130 && i < 170 ? 0.3 : 0)));

export const mockTrack: Track = {
  track_id: "mock", title: "Piesa demo", duration_sec: 184.2, bpm: 124,
  audio_url: "/mock/audio.mp3", waveform: wave,
  hooks: [
    { hook_id: "h1", start_sec: 62.4, end_sec: 74.4, score: 91, label: "Refren", reason: "Cea mai mare energie și se repetă de 3 ori în piesă." },
    { hook_id: "h2", start_sec: 118.0, end_sec: 130.0, score: 78, label: "Drop", reason: "Densitate mare de lovituri imediat după o pauză." },
    { hook_id: "h3", start_sec: 14.1, end_sec: 26.1, score: 64, label: "Vers puternic", reason: "Intrare vocală clară, energie peste medie." },
  ],
};

const STYLES: VariantStyle[] = ["punch", "pov", "lyric"];
const SCORES = [88, 81, 70, 79, 74, 62, 71, 66, 55];
const CAPTIONS: Record<VariantStyle, string> = {
  punch: "când intră partea asta",
  pov: "POV: o ai în cap toată ziua",
  lyric: "Piesa demo",
};

// Split a total score into the 4 parts without exceeding any max (30/25/25/20).
function breakdown(score: number): ScoreBreakdown {
  const caps = [30, 25, 25, 20];
  const parts = caps.map((c) => Math.floor((score * c) / 100));
  let rest = score - parts.reduce((a, b) => a + b, 0);
  for (let i = 0; rest > 0 && i < 4; i++) {
    const add = Math.min(rest, caps[i] - parts[i]);
    parts[i] += add; rest -= add;
  }
  return { hook: parts[0], length: parts[1], cut_density: parts[2], caption: parts[3] };
}

function makeVariants(hooks = mockTrack.hooks, bonus = 0, tag = ""): Variant[] {
  return hooks.flatMap((h) => {
    const hi = mockTrack.hooks.findIndex((x) => x.hook_id === h.hook_id);
    return STYLES.map((s, si) => {
      const score = Math.min(100, SCORES[hi * 3 + si] + bonus - si);
      return {
        variant_id: `${h.hook_id}-${s}${tag}`, hook_id: h.hook_id, style: s,
        video_url: `/mock/${si + 1}.mp4`, thumb_url: `/mock/${si + 1}.jpg`,
        duration_sec: s === "punch" ? 9 : s === "pov" ? 12 : 15,
        caption: CAPTIONS[s],
        post_text: "Pune-o pe repeat și spune-mi dacă nu-ți rămâne în cap.",
        hashtags: ["muzicaromaneasca", "refren", "fyp"],
        score, score_breakdown: breakdown(score),
        reason: "Hook puternic din prima secundă, tăieturi pe beat.",
        caption_analysis: captionAnalysis(breakdown(score).caption, false),
        score_default: score,
      };
    });
  });
}

function makeResults(vs: Variant[], sec: number): Results {
  const sorted = [...vs].sort((a, b) => b.score - a.score);
  const avg = Math.round(sorted.reduce((a, v) => a + v.score, 0) / sorted.length);
  return {
    track_id: "mock", winner_variant_id: sorted[0].variant_id, variants: sorted,
    summary: {
      variants_generated: sorted.length, best_score: sorted[0].score, avg_score: avg,
      generation_sec: sec, manual_hours_saved: Math.round((sorted.length * 40) / 60),
    },
    explanation: `Varianta ${sorted[0].variant_id} a câștigat cu ${sorted[0].score} de puncte. Hook-ul pornește din prima secundă, durează ${sorted[0].duration_sec} s și taie pe fiecare beat.`,
  };
}

// Mock job state: one active job at a time.
let all: Variant[] = makeVariants();
let tick = 0;

export function mockStart(hookIds?: string[]): Job {
  tick = 0;
  // Evolve path: only the requested hook(s), slightly better ("next generation").
  all = hookIds && hookIds.length < 3
    ? makeVariants(mockTrack.hooks.filter((h) => hookIds.includes(h.hook_id)), 6, "-g2")
    : makeVariants();
  return mockJob();
}

export function mockJob(): Job {
  const done = Math.min(all.length, tick * 2);
  tick++;
  return { job_id: "mock-job", track_id: "mock", status: done >= all.length ? "done" : "running",
           progress: done / all.length, done, total: all.length, variants: all.slice(0, done), error: null };
}

export function mockResults(): Results {
  return makeResults(all, all.length === 9 ? 48.3 : 17.9);
}

// ---------------------------------------------------------------------------
// v2 mocks. Same shapes as CONTRACT.md "v2 additions".
// ---------------------------------------------------------------------------

// Split `total` caption points (0–20) over the rubric without exceeding any max.
export function captionAnalysis(total: number, edited: boolean, source: "ai" | "rules" = "rules"): CaptionAnalysis {
  let rest = Math.max(0, Math.min(20, total));
  const criteria = RUBRIC.map((c) => {
    const points = Math.min(c.max, Math.floor((total * c.max) / 20));
    rest -= points;
    return { ...c, points };
  });
  for (const c of criteria) { const add = Math.min(rest, c.max - c.points); c.points += add; rest -= add; }
  return { criteria, reason: "Text scurt, cu un detaliu concret; lipsește o adresare directă.", source, edited };
}

const activity = Array.from({ length: 400 }, (_, i) =>
  Math.min(1, 0.2 + 0.6 * Math.abs(Math.sin(i / 23)) + (i > 60 && i < 110 ? 0.2 : 0)));

function segBreakdown(score: number) {
  const caps = [35, 25, 20, 20];
  const parts = caps.map((c) => Math.floor((score * c) / 100));
  let rest = score - parts.reduce((a, b) => a + b, 0);
  for (let i = 0; rest > 0 && i < 4; i++) { const add = Math.min(rest, caps[i] - parts[i]); parts[i] += add; rest -= add; }
  return { motion: parts[0], change: parts[1], quality: parts[2], opening: parts[3] };
}

function seg(id: string, start: number, end: number, score: number, label: string, reason: string): VideoSegment {
  return { segment_id: id, start_sec: start, end_sec: end, score, label, reason, breakdown: segBreakdown(score) };
}

export const mockVideo: TrackVideo = {
  video_url: "/mock/1.mp4", duration_sec: 96.0,
  filmstrip_url: "/mock/1.jpg", filmstrip_frames: 1,
  activity,
  segments: [
    seg("v1", 14.0, 24.0, 84, "Mișcare intensă", "Cea mai multă mișcare din clip și începe direct în acțiune."),
    seg("v2", 41.5, 50.0, 72, "Schimbări rapide", "Multe schimbări de cadru, potrivite pentru tăieturi pe beat."),
    seg("v3", 70.0, 82.0, 61, "Cadru clar", "Imagine clară și bine luminată, mișcare moderată."),
  ],
};

// Landscape (16:9) source: the backend centre-crops it to 9:16 clips, and the UI shows that crop.
// Sprite is 12 ffmpeg testsrc2 frames of 192x108 (synthetic placeholder, not team b-roll).
export const mockVideoLandscape: TrackVideo = {
  ...mockVideo, filmstrip_url: "/mock/landscape-strip.jpg", filmstrip_frames: 12,
};

export const mockModelDefault: ModelInfo = { kind: "default", n_videos: 0, confidence: 0, changes: [], sample: false };
export const mockModelSample: ModelInfo = {
  kind: "adapted", n_videos: 24, confidence: 0.71, sample: true,
  changes: [
    "Clipurile de 9–11 s au ținut publicul mai mult: banda ideală s-a mutat de la 7–15 s la 8–13 s.",
    "Textele cu un detaliu concret au mers mai bine: curiozitatea valorează acum 8 puncte din 20.",
  ],
};
let model: ModelInfo = mockModelDefault;

export function mockEditCaption(variantId: string, caption: string): Results {
  all = all.map((v) => {
    if (v.variant_id !== variantId) return v;
    const cap = Math.min(20, 8 + Math.min(caption.split(/\s+/).filter(Boolean).length, 6) * 2);
    const sb = { ...v.score_breakdown, caption: cap };
    const score = sb.hook + sb.length + sb.cut_density + sb.caption;
    return { ...v, caption, score_breakdown: sb, score, score_default: score, caption_analysis: captionAnalysis(cap, true) };
  });
  return mockResults();
}

export function mockTrackWithVideo(): Track {
  return { ...mockTrack, video: mockVideoLandscape };   // "Folosește video-ul demo" → landscape, to show the crop
}

export function mockSetSegments(edits: SegmentEdit[]): Track {
  const segments = mockVideoLandscape.segments.map((s) => {
    const e = edits.find((x) => x.segment_id === s.segment_id);
    if (!e) return s;
    const score = Math.max(30, Math.min(95, Math.round(s.score - Math.abs((e.end_sec - e.start_sec) - 10) * 2)));
    return { ...s, start_sec: e.start_sec, end_sec: e.end_sec, score, breakdown: segBreakdown(score) };
  });  // stable order v1, v2, v3: never re-sort
  return { ...mockTrack, video: { ...mockVideoLandscape, segments } };
}

export function mockGetModel(): ModelInfo { return model; }
export function mockSetModel(sample: boolean): ModelInfo { model = sample ? mockModelSample : { ...mockModelSample, sample: false }; return model; }
export function mockResetModel(): ModelInfo { model = mockModelDefault; return model; }

export function mockRescore(): Results {
  const adapted = model.kind === "adapted";
  const vs = all.map((v, i) => {
    const base = v.score_default ?? v.score;
    const delta = adapted ? ((i * 7) % 9) - 4 : 0;
    const sb = { ...v.score_breakdown, length: Math.max(0, Math.min(25, v.score_breakdown.length + delta)) };
    const score = sb.hook + sb.length + sb.cut_density + sb.caption;
    return { ...v, score_breakdown: sb, score, score_default: base };
  });
  return { ...makeResults(vs, 48.3), model };
}

// v2 T: hidden AI test panel. Mock mode has no server, so it reports "no AI key" like a keyless backend.
export function mockAiStatus(): AiStatus {
  return { provider: "template", model: null, scoring: "rules", last: null };
}
export function mockAiTest(caption: string): AiTestResult {
  const a = captionAnalysis(12, false);
  return {
    ok: false, provider: "template", model: null, caption, latency_ms: null, ai: null,
    rules: { points: a.criteria.reduce((n, c) => n + c.points, 0), criteria: a.criteria, reason: a.reason },
    message: "Date mock: fără server, deci fără apel AI.",
  };
}
