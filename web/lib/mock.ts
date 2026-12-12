// lib/mock.ts — same shape as the real API. 3 sample clips reused for 9 variants.
import type { Track, Job, Results, Variant, VariantStyle, ScoreBreakdown } from "./types";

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
