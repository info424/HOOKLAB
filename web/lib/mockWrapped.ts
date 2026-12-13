// Wrapped mocks, same shapes as CONTRACT.md "Beach Please Wrapped". The lineup mirrors api/assets/wrapped/lineup.json.
import type { Job, Lineup, Wrapped, WrappedRequest } from "./types";
import lineup from "../public/mock/wrapped-lineup.json";

export const mockLineup: Lineup = lineup as Lineup;

export const mockWrapped: Wrapped = {
  wrapped_id: "demo",
  nickname: "andrei",
  stats: { sets_seen: 7, nights: 3, minutes_live: 580, top_stage: "Main Stage", latest_end: "02:30", top_day: "Sâmbătă" },
  persona: { name: "Night Owl", line: "Când s-a stins scena, tu abia te încălzeai." },
  slides: [
    { kind: "count", big: "7 concerte", line: "în 3 nopți la Costinești", color: "#FF4D2E" },
    { kind: "hours", big: "9h 40m", line: "de muzică live", color: "#7B2CFF" },
    { kind: "stage", big: "Main Stage", line: "ai rămas până la 02:30", color: "#00B386" },
    { kind: "persona", big: "Night Owl", line: "Când s-a stins scena, tu abia te încălzeai.", color: "#111111" },
  ],
  video_url: "/mock/1.mp4",
  thumb_url: "/mock/1.jpg",
  duration_sec: 15,
  share_text: "Vara mea la Beach, Please! în 15 secunde. Tu câte concerte ai prins?",
  hashtags: ["beachplease", "wrapped", "5gang", "costinesti"],
  hook: { track_id: "demo", hook_id: "h1", start_sec: 136.07, end_sec: 151.07 },
  ai_label: "Generat cu AI · HOOKLAB",
};

let polls = 0;
export function mockCreateWrapped(body: WrappedRequest): Job {
  polls = 0;
  return { job_id: "mock-wrapped", track_id: body.track_id, wrapped_id: "demo", status: "running",
           progress: 0.2, done: 0, total: 1, variants: [], error: null };
}
export function mockWrappedJob(): Job {
  polls++;
  const done = polls >= 3;
  return { job_id: "mock-wrapped", track_id: "demo", wrapped_id: "demo", status: done ? "done" : "running",
           progress: done ? 1 : 0.2 + polls * 0.25, done: done ? 1 : 0, total: 1, variants: [], error: null };
}
