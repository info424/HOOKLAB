import type { Track, Job, Results, ModelInfo, SegmentEdit, AiStatus, AiTestResult } from "./types";
import {
  mockTrack, mockStart, mockJob, mockResults,
  mockEditCaption, mockTrackWithVideo, mockSetSegments,
  mockGetModel, mockSetModel, mockResetModel, mockRescore,
  mockAiStatus, mockAiTest,
} from "./mock";

const BASE = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/+$/, "");
export const MOCK = process.env.NEXT_PUBLIC_USE_MOCK === "1";

// Keeps the HTTP status, so polling can tell "job is gone" (404) from a network blip.
export class ApiRequestError extends Error {
  constructor(message: string, readonly status: number) { super(message); }
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  let r: Response;
  try {
    r = await fetch(BASE + path, init);
  } catch {
    throw new Error("Nu pot contacta serverul. Verifică conexiunea sau folosește piesa demo.");
  }
  const body = await r.json().catch(() => null);
  if (!r.ok) throw new ApiRequestError(body?.error?.message ?? `Eroare ${r.status}`, r.status);
  if (!body) throw new ApiRequestError("Răspuns invalid de la server.", r.status);
  return body as T;
}
const wait = (ms: number) => new Promise((res) => setTimeout(res, ms));

export async function health(): Promise<boolean> {
  if (MOCK) return true;
  try { await req("/api/health"); return true; } catch { return false; }
}

export async function uploadTrack(file: File, title = "", notes = ""): Promise<Track> {
  if (MOCK) { await wait(1500); return mockTrack; }
  const fd = new FormData();
  fd.append("file", file); fd.append("title", title); fd.append("notes", notes);
  return req<Track>("/api/tracks", { method: "POST", body: fd });
}

export async function getTrack(id: string): Promise<Track> {
  if (MOCK) { await wait(400); return mockTrack; }
  return req<Track>(`/api/tracks/${id}`);
}

export async function startVariants(id: string, hookIds?: string[]): Promise<Job> {
  if (MOCK) return mockStart(hookIds);
  return req<Job>(`/api/tracks/${id}/variants`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(hookIds ? { hook_ids: hookIds } : {}),
  });
}

export async function getJob(jobId: string): Promise<Job> {
  if (MOCK) return mockJob();
  // A hung request must not stall the polling loop.
  return req<Job>(`/api/jobs/${jobId}`, { signal: AbortSignal.timeout(10_000) });
}

export async function getResults(id: string): Promise<Results> {
  if (MOCK) return mockResults();
  return req<Results>(`/api/tracks/${id}/results`);
}

// ---- v2 (CONTRACT.md "v2 additions") ----

export async function editCaption(trackId: string, variantId: string, caption: string): Promise<Results> {
  if (MOCK) { await wait(1200); return mockEditCaption(variantId, caption); }
  return req<Results>(`/api/tracks/${trackId}/variants/${variantId}`, {
    method: "PATCH", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ caption }),
  });
}

export async function uploadVideo(trackId: string, file: File): Promise<Track> {
  if (MOCK) { await wait(2000); return mockTrackWithVideo(); }
  const fd = new FormData();
  fd.append("file", file); fd.append("rights", "1");  // UI requires the rights checkbox before calling
  return req<Track>(`/api/tracks/${trackId}/video`, { method: "POST", body: fd });
}

export async function setSegments(trackId: string, segments: SegmentEdit[]): Promise<Track> {
  if (MOCK) { await wait(200); return mockSetSegments(segments); }
  return req<Track>(`/api/tracks/${trackId}/video/segments`, {
    method: "PUT", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ segments }),
  });
}

export async function getModel(): Promise<ModelInfo> {
  if (MOCK) return mockGetModel();
  return req<ModelInfo>("/api/model");
}

// Pass a CSV file, or nothing to load the bundled sample data.
export async function uploadModel(file?: File): Promise<ModelInfo> {
  if (MOCK) { await wait(600); return mockSetModel(!file); }
  const fd = new FormData();
  if (file) fd.append("file", file); else fd.append("sample", "1");
  return req<ModelInfo>("/api/model", { method: "POST", body: fd });
}

export async function resetModel(): Promise<ModelInfo> {
  if (MOCK) return mockResetModel();
  return req<ModelInfo>("/api/model", { method: "DELETE" });
}

export async function rescore(trackId: string): Promise<Results> {
  if (MOCK) { await wait(200); return mockRescore(); }
  return req<Results>(`/api/tracks/${trackId}/rescore`, { method: "POST" });
}

// v2 T: hidden AI test panel (key A)
export async function getAiStatus(): Promise<AiStatus> {
  if (MOCK) return mockAiStatus();
  return req<AiStatus>("/api/ai");
}

export async function runAiTest(caption: string): Promise<AiTestResult> {
  if (MOCK) { await wait(700); return mockAiTest(caption); }
  return req<AiTestResult>("/api/ai/test", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ caption }),
  });
}

// ---- Beach Please Wrapped (CONTRACT.md "Beach Please Wrapped") ----
import type { Lineup, Wrapped, WrappedRequest } from "./types";
import { mockLineup, mockWrapped, mockCreateWrapped, mockWrappedJob } from "./mockWrapped";

export async function getLineup(): Promise<Lineup> {
  if (MOCK) { await wait(300); return mockLineup; }
  return req<Lineup>("/api/wrapped/lineup");
}

export async function createWrapped(body: WrappedRequest): Promise<Job> {
  if (MOCK) { await wait(400); return mockCreateWrapped(body); }
  return req<Job>("/api/wrapped", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
}

// Wrapped jobs are polled on the same /api/jobs route; in mock mode they have their own fake progress.
export async function getWrappedJob(jobId: string): Promise<Job> {
  if (MOCK) { await wait(700); return mockWrappedJob(); }
  return req<Job>(`/api/jobs/${jobId}`, { signal: AbortSignal.timeout(10_000) });
}

export async function getWrapped(id: string): Promise<Wrapped> {
  if (MOCK) { await wait(300); return mockWrapped; }
  return req<Wrapped>(`/api/wrapped/${id}`);
}
