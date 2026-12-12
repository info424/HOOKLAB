import type { Track, Job, Results } from "./types";
import { mockTrack, mockStart, mockJob, mockResults } from "./mock";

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
