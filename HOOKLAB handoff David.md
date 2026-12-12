David · frontend și experiența vizuală · echipa Matrix, HACKSTAGE

# Un ecran, trei stări, citit de la 4 metri

Tu deții ce văd juriul și camera: încarci piesa, vezi hook-urile pe waveform și le asculți, apoi vezi cele 9 variante cu scorul lor și câștigătoarea explicată. Lucrezi pe mock până vine API-ul lui Daniel.

## La ora 18 din 24 trebuie să existe

1. Link public pe Vercel, viu de la ora 12.
2. Cele 3 stări legate la API-ul real, după contract.
3. Player care pornește din hook, pe waveform și în clipuri.
4. Dashboard-ul câștigătoarei: scor, bare, explicație, 3 numere.
5. Butonul „Folosește piesa demo” care ajunge la rezultate în sub 5 s.

[Orar](#orar) [Tehnologii](#stack) [Structură](#structura) [Contract API](#contract) [Pas cu pas](#pasi) [Cele 6 click-uri](#demo) [Capcane](#capcane) [Plan B](#plan-b)

## Orarul tău pe 24 de ore

0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 22 23

Setup + contract

Cele 3 stări pe mock

Check 1

Polish proiector + dashboard

Legare la API + Vercel

Check 2

Bug-uri din script

Repetiție tehnică

Freeze, operezi demo-ul

Somn

Aliniat la planul echipei. Blocurile închise la culoare sunt momentele în care toată echipa se oprește.

## Tehnologiile

| Ce | Alegere | De ce |
| --- | --- | --- |
| Runtime | Node 22 LTS | Cerut de Next.js curent. |
| Framework | Next.js (ultima versiune prin `create-next-app@latest`), App Router, TypeScript | Deploy pe Vercel dintr-o comandă. Totul e client-side, fără server propriu. |
| Stil | Tailwind CSS (vine cu create-next-app) | Rapid, fără fișiere CSS separate. |
| Waveform | wavesurfer.js v7 + plugin-ul Regions | Afișează vârfurile primite de la backend și redă direct o regiune. |
| Video | `<video>` nativ | mp4 H.264 merge peste tot, fără bibliotecă. |
| Date | `fetch` + `useState`, poll la 1 s | Fără React Query, fără Redux. Un ecran, o mașină de stări. |
| Deploy | Vercel | Link public HTTPS; Root Directory = `web`. |

Ce verifici la ora 0: Node 22, cont Vercel legat de GitHub, acces la repo-ul `hooklab`, Chrome pe laptopul de scenă.

## Structura `web/`

```
web/
  app/
    layout.tsx           # fontul, fundal închis, metadata
    page.tsx             # UN ecran, mașina de stări: upload -> hooks -> variants
    globals.css
  components/
    UploadPanel.tsx      # starea 1: drag & drop + „Folosește piesa demo”
    HookWaveform.tsx     # starea 2: waveform, 3 regiuni, play din hook
    VariantGrid.tsx      # starea 3: grila de 9 + progres
    VariantCard.tsx      # un clip, scorul mare, motivul
    WinnerPanel.tsx      # dashboard-ul de rezultate: câștigătoarea și de ce
  lib/
    types.ts             # contractul, copiat exact
    api.ts               # fetch real sau mock, după NEXT_PUBLIC_USE_MOCK
    mock.ts              # date fixe pe același format
  public/mock/           # audio.mp3 + 3 mp4 + 3 jpg de probă (le primești de la Andrei/Daniel)
```

Branch-uri scurte `david/mock`, `david/dashboard`, merge în `main` la fiecare pas terminat. Lucrezi doar în `web/`.

## Contractul de API, identic în documentul lui Daniel și al lui David

Tu consumi asta. Scrii tipurile exact cum sunt aici în `web/lib/types.ts` și construiești mock-ul pe același format, ca la integrare să schimbi doar URL-ul. Contractul se citește cu voce tare la ora 0 și se îngheață la ora 1. Orice schimbare după aceea e doar **aditivă** și se anunță în grupul echipei. Copia oficială stă în repo la `CONTRACT.md`.

### Reguli generale

- Bază: variabila `NEXT_PUBLIC_API_URL`. Local `http://localhost:8000`, public URL-ul HTTPS de la Railway pe care îl dă Daniel cel târziu la ora 11.
- Tot ce vine e JSON UTF-8, câmpuri în `snake_case`. Timpii sunt în secunde (float, 2 zecimale), scorurile sunt întregi 0–100.
- Toate URL-urile media sunt absolute și servite de backend sub `/media/...`.
- Erorile au mereu forma `{"error": {"code": "BAD_AUDIO", "message": "..."}}` cu status 4xx sau 5xx. Coduri: `BAD_AUDIO`, `TOO_LARGE`, `NOT_FOUND`, `NOT_READY`, `PIPELINE_FAILED`.
- `track_id = "demo"` există mereu, servit din cache. Pentru el, `POST .../variants` poate răspunde cu un job direct în `"done"`. Frontend-ul tratează asta normal.

| Metodă | Cale | Trimite | Primește |
| --- | --- | --- | --- |
| GET | `/api/health` | nimic | `{"status":"ok"}` |
| POST | `/api/tracks` | multipart: `file` (mp3 sau wav, max 20 MB), `title` opțional, `notes` opțional (versurile refrenului, vibe) | `200 Track`. Sincron, 5–20 s. Frontend-ul arată stare de încărcare. |
| GET | `/api/tracks/{track_id}` | nimic | `200 Track` |
| POST | `/api/tracks/{track_id}/variants` | JSON `{"hook_ids": ["h1","h2","h3"]}`, opțional (implicit toate) | `202 Job` |
| GET | `/api/jobs/{job_id}` | nimic. Poll la 1 secundă. | `200 Job` |
| GET | `/api/tracks/{track_id}/results` | nimic | `200 Results`, sau `409 NOT_READY` dacă jobul nu e gata |

### Tipurile

```
// lib/types.ts (David) = app/models.py (Daniel). Aceleași nume, același format.
export type Hook = {
  hook_id: string;      // "h1" | "h2" | "h3", h1 = cel mai bun
  start_sec: number;    // secunde, 2 zecimale
  end_sec: number;      // end_sec - start_sec între 8 și 15
  score: number;        // întreg 0–100
  label: string;        // "Refren" | "Drop" | "Vers puternic"
  reason: string;       // o propoziție în română
};

export type Track = {
  track_id: string;     // "t_8f3a1c" sau "demo"
  title: string;
  duration_sec: number;
  bpm: number;
  audio_url: string;    // URL absolut către mp3
  waveform: number[];   // EXACT 400 valori între 0 și 1
  hooks: Hook[];        // EXACT 3, sortate după score descrescător
};

export type VariantStyle = "lyric" | "punch" | "pov";

export type ScoreBreakdown = {
  hook: number;         // max 30: cât de puternic e hook-ul și dacă pornește în prima secundă
  length: number;       // max 25: durata ideală 7–15 s
  cut_density: number;  // max 25: ritmul tăieturilor, ideal 0,5–1,5 tăieturi/s
  caption: number;      // max 20: text scurt, 3–8 cuvinte
};

export type Variant = {
  variant_id: string;   // "h1-punch"
  hook_id: string;
  style: VariantStyle;
  video_url: string;    // mp4 720x1280, H.264 + AAC, sunetul pornește direct din hook
  thumb_url: string;    // jpg 360x640
  duration_sec: number;
  caption: string;      // textul ars pe video
  post_text: string;    // descrierea pentru postare
  hashtags: string[];   // fără "#", max 5
  score: number;        // suma din score_breakdown, 0–100
  score_breakdown: ScoreBreakdown;
  reason: string;       // o propoziție: de ce are scorul ăsta
};

export type Job = {
  job_id: string;
  track_id: string;
  status: "queued" | "running" | "done" | "failed";
  progress: number;     // 0–1
  done: number;
  total: number;        // 9 = 3 hook-uri x 3 stiluri
  variants: Variant[];  // cele gata până acum, în ordinea terminării
  error: string | null;
};

export type Results = {
  track_id: string;
  winner_variant_id: string;
  variants: Variant[];  // TOATE, sortate după score descrescător
  summary: {
    variants_generated: number;
    best_score: number;
    avg_score: number;
    generation_sec: number;      // cât a durat generarea, măsurat
    manual_hours_saved: number;  // estimare: variants_generated x 40 min / 60
  };
  explanation: string;  // 2–3 propoziții în română: de ce a câștigat varianta
};

export type ApiError = { error: { code: string; message: string } };
```

### Exemple reale de răspuns

```
// GET /api/tracks/demo  (prescurtat)
{
  "track_id": "demo",
  "title": "Nopți pe Lipscani",
  "duration_sec": 184.2,
  "bpm": 124,
  "audio_url": "https://API/media/demo/audio.mp3",
  "waveform": [0.02, 0.05, 0.31, "... 400 valori ..."],
  "hooks": [
    { "hook_id": "h1", "start_sec": 62.4, "end_sec": 74.4, "score": 91,
      "label": "Refren", "reason": "Cea mai mare energie și se repetă de 3 ori în piesă." },
    { "hook_id": "h2", "start_sec": 118.0, "end_sec": 130.0, "score": 78,
      "label": "Drop", "reason": "Densitate mare de lovituri imediat după o pauză." },
    { "hook_id": "h3", "start_sec": 14.1, "end_sec": 26.1, "score": 64,
      "label": "Vers puternic", "reason": "Intrare vocală clară, energie peste medie." }
  ]
}

// GET /api/jobs/j_41c2 cât rulează
{ "job_id": "j_41c2", "track_id": "demo", "status": "running",
  "progress": 0.44, "done": 4, "total": 9, "variants": [ /* 4 x Variant */ ], "error": null }

// un Variant
{ "variant_id": "h1-punch", "hook_id": "h1", "style": "punch",
  "video_url": "https://API/media/demo/h1-punch.mp4",
  "thumb_url": "https://API/media/demo/h1-punch.jpg",
  "duration_sec": 9.0,
  "caption": "când refrenul ăsta intră la 2 noaptea",
  "post_text": "Pune-l pe repeat și spune-mi dacă nu-ți rămâne în cap.",
  "hashtags": ["muzicaromaneasca", "refren", "fyp"],
  "score": 88,
  "score_breakdown": { "hook": 27, "length": 25, "cut_density": 21, "caption": 15 },
  "reason": "Hook puternic din prima secundă, durată ideală, tăieturi pe beat." }
```

Datele din exemple sunt de probă, ca formă. Piesa demo reală o alege Andrei.

## Ghidul pas cu pas

1 ora 0–1

### Setup și contractul

Toți trei la masă, citiți contractul. Tu generezi proiectul Next.js în folderul `web/` al repo-ului și pui tipurile din contract, neschimbate, în `lib/types.ts`.

```
# Node 22 LTS (node -v). În rădăcina repo-ului hooklab:
npx create-next-app@latest web --ts --tailwind --eslint --app --no-src-dir --import-alias "@/*" --use-npm
cd web
npm i wavesurfer.js            # v7: waveform + plugin de regiuni pentru hook-uri
cat > .env.local <<'EOF'
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_USE_MOCK=1
EOF
mkdir -p public/mock components lib
npm run dev                    # http://localhost:3000
```

**Gata când:** `npm run dev` pornește, `lib/types.ts` e în repo și compilează.

2 ora 1–3

### Mock-ul și stratul de API

Lucrezi pe date fixe ca să nu aștepți backend-ul. Același format ca API-ul real, deci la integrare schimbi doar `NEXT_PUBLIC_USE_MOCK=0`. În `public/mock/` pui un mp3 și 3 clipuri verticale scurte (le primești de la Andrei).

```
// lib/api.ts
import type { Track, Job, Results } from "./types";
import { mockTrack, mockJob, mockResults } from "./mock";

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const MOCK = process.env.NEXT_PUBLIC_USE_MOCK === "1";

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(BASE + path, init);
  const body = await r.json().catch(() => null);
  if (!r.ok) throw new Error(body?.error?.message ?? `Eroare ${r.status}`);
  return body as T;
}
const wait = (ms: number) => new Promise((res) => setTimeout(res, ms));

export async function uploadTrack(file: File, title = "", notes = ""): Promise<Track> {
  if (MOCK) { await wait(1500); return mockTrack; }
  const fd = new FormData();
  fd.append("file", file); fd.append("title", title); fd.append("notes", notes);
  return req<Track>("/api/tracks", { method: "POST", body: fd });
}
export async function getTrack(id: string): Promise<Track> {
  return MOCK ? mockTrack : req<Track>(`/api/tracks/${id}`);
}
export async function startVariants(id: string, hookIds?: string[]): Promise<Job> {
  if (MOCK) return mockJob(0);
  return req<Job>(`/api/tracks/${id}/variants`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(hookIds ? { hook_ids: hookIds } : {}),
  });
}
let mockTick = 0;
export async function getJob(jobId: string): Promise<Job> {
  if (MOCK) return mockJob(++mockTick);
  return req<Job>(`/api/jobs/${jobId}`);
}
export async function getResults(id: string): Promise<Results> {
  return MOCK ? mockResults : req<Results>(`/api/tracks/${id}/results`);
}
```

```
// lib/mock.ts  — aceeași formă ca API-ul real. 3 clipuri de probă refolosite pentru 9 variante.
import type { Track, Job, Results, Variant, VariantStyle } from "./types";

const wave = Array.from({ length: 400 }, (_, i) =>
  Math.min(1, 0.25 + 0.5 * Math.abs(Math.sin(i / 17)) + (i > 130 && i < 170 ? 0.3 : 0)));

export const mockTrack: Track = {
  track_id: "mock", title: "Piesa demo", duration_sec: 184.2, bpm: 124,
  audio_url: "/mock/audio.mp3", waveform: wave,
  hooks: [
    { hook_id: "h1", start_sec: 62.4, end_sec: 74.4, score: 91, label: "Refren", reason: "Cea mai mare energie și se repetă de 3 ori." },
    { hook_id: "h2", start_sec: 118.0, end_sec: 130.0, score: 78, label: "Drop", reason: "Lovituri dese după o pauză." },
    { hook_id: "h3", start_sec: 14.1, end_sec: 26.1, score: 64, label: "Vers puternic", reason: "Intrare vocală clară." },
  ],
};

const styles: VariantStyle[] = ["punch", "pov", "lyric"];
const scores = [88, 81, 70, 79, 74, 62, 71, 66, 55];
const all: Variant[] = mockTrack.hooks.flatMap((h, hi) => styles.map((s, si) => {
  const score = scores[hi * 3 + si];
  return {
    variant_id: `${h.hook_id}-${s}`, hook_id: h.hook_id, style: s,
    video_url: `/mock/${si + 1}.mp4`, thumb_url: `/mock/${si + 1}.jpg`,
    duration_sec: s === "punch" ? 9 : s === "pov" ? 12 : 15,
    caption: s === "pov" ? "POV: o ai în cap toată ziua" : s === "punch" ? "când intră partea asta" : "Piesa demo",
    post_text: "Pune-o pe repeat.", hashtags: ["muzicaromaneasca", "fyp"],
    score, score_breakdown: { hook: Math.round(score * 0.3), length: 25, cut_density: 20, caption: score - Math.round(score * 0.3) - 45 },
    reason: "Hook puternic din prima secundă și tăieturi pe ritm.",
  };
}));

export function mockJob(tick: number): Job {
  const done = Math.min(9, tick * 2);
  return { job_id: "mock-job", track_id: "mock", status: done >= 9 ? "done" : "running",
           progress: done / 9, done, total: 9, variants: all.slice(0, done), error: null };
}

const sorted = [...all].sort((a, b) => b.score - a.score);
export const mockResults: Results = {
  track_id: "mock", winner_variant_id: sorted[0].variant_id, variants: sorted,
  summary: { variants_generated: 9, best_score: sorted[0].score, avg_score: 72, generation_sec: 48.3, manual_hours_saved: 6 },
  explanation: "Varianta h1-punch a câștigat cu 88 de puncte. Hook-ul pornește din prima secundă, durează 9 s și taie pe fiecare beat.",
};
```

**Gata când:** Cu `NEXT_PUBLIC_USE_MOCK=1`, funcțiile din `api.ts` întorc date și poll-ul ajunge la 9 din 9.

3 ora 3–6

### Un ecran, trei stări

Starea 1: încarci piesa. Starea 2: vezi hook-urile pe waveform și le asculți. Starea 3: grila de variante cu progres, apoi câștigătoarea sus. Toate în `page.tsx`, fără rutare, fără bibliotecă de state.

```
// app/page.tsx — o singură pagină, trei stări
"use client";
import { useEffect, useRef, useState } from "react";
import type { Track, Job, Results } from "@/lib/types";
import * as api from "@/lib/api";
import UploadPanel from "@/components/UploadPanel";
import HookWaveform from "@/components/HookWaveform";
import VariantGrid from "@/components/VariantGrid";
import WinnerPanel from "@/components/WinnerPanel";

type Stage = "upload" | "hooks" | "variants";

export default function Home() {
  const [stage, setStage] = useState<Stage>("upload");
  const [track, setTrack] = useState<Track | null>(null);
  const [job, setJob] = useState<Job | null>(null);
  const [results, setResults] = useState<Results | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);

  async function run<T>(fn: () => Promise<T>) {
    setBusy(true); setError(null);
    try { return await fn(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  const onUpload = (f: File, notes: string) => run(async () => { setTrack(await api.uploadTrack(f, "", notes)); setStage("hooks"); });
  const onDemo = () => run(async () => { setTrack(await api.getTrack("demo")); setStage("hooks"); });
  const onGenerate = () => run(async () => {
    const j = await api.startVariants(track!.track_id);
    setJob(j); setResults(null); setStage("variants");
    if (j.status === "done") setResults(await api.getResults(track!.track_id));
    else poll(j.job_id);
  });

  function poll(jobId: string) {
    timer.current = setInterval(async () => {
      try {
        const j = await api.getJob(jobId); setJob(j);
        if (j.status === "done" || j.status === "failed") {
          clearInterval(timer.current!);
          if (j.status === "done") setResults(await api.getResults(j.track_id));
          else setError(j.error ?? "Generarea a eșuat.");
        }
      } catch { /* o eroare de rețea nu oprește poll-ul */ }
    }, 1000);
  }
  useEffect(() => () => { if (timer.current) clearInterval(timer.current); }, []);

  return (
    <main className="min-h-screen bg-neutral-950 text-white px-8 py-6">
      <header className="flex items-baseline justify-between mb-6">
        <h1 className="text-4xl font-bold">HOOKLAB</h1>
        {stage !== "upload" && <button className="text-lg underline" onClick={() => { setStage("upload"); setTrack(null); setJob(null); setResults(null); }}>Piesă nouă</button>}
      </header>
      {error && <p role="alert" className="mb-4 rounded bg-red-600 px-4 py-3 text-xl">{error}</p>}
      {stage === "upload" && <UploadPanel busy={busy} onUpload={onUpload} onDemo={onDemo} />}
      {stage !== "upload" && track && <HookWaveform track={track} onGenerate={onGenerate} busy={busy} compact={stage === "variants"} />}
      {stage === "variants" && job && (
        <>
          {results && <WinnerPanel results={results} />}
          <VariantGrid job={job} results={results} />
        </>
      )}
    </main>
  );
}
```

```
// components/UploadPanel.tsx
"use client";
import { useState } from "react";

export default function UploadPanel({ busy, onUpload, onDemo }:
  { busy: boolean; onUpload: (f: File, notes: string) => void; onDemo: () => void }) {
  const [notes, setNotes] = useState("");
  const [over, setOver] = useState(false);
  const pick = (f?: File) => f && onUpload(f, notes);
  return (
    <section className="max-w-3xl">
      <label onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
        onDrop={(e) => { e.preventDefault(); setOver(false); pick(e.dataTransfer.files[0]); }}
        className={`block cursor-pointer rounded border-4 border-dashed p-16 text-center text-3xl ${over ? "border-yellow-300" : "border-neutral-600"}`}>
        {busy ? "Caut hook-urile..." : "Trage piesa aici sau apasă ca s-o alegi"}
        <input type="file" accept="audio/mpeg,audio/wav,.mp3,.wav" className="sr-only" disabled={busy}
               onChange={(e) => pick(e.target.files?.[0])} />
      </label>
      <textarea value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Opțional: versurile refrenului, vibe-ul piesei"
        className="mt-4 w-full rounded bg-neutral-900 p-4 text-xl" rows={2} />
      <button onClick={onDemo} disabled={busy} className="mt-4 text-xl underline">Folosește piesa demo</button>
    </section>
  );
}
```

Waveform-ul primește vârfurile gata calculate de la backend, deci nu decodează audio în browser. Click pe un hook pornește piesa exact din hook.

```
// components/HookWaveform.tsx
"use client";
import { useEffect, useRef, useState } from "react";
import type { Track } from "@/lib/types";

const COLORS = ["rgba(255,230,0,.45)", "rgba(124,196,255,.4)", "rgba(110,231,168,.4)"];

export default function HookWaveform({ track, onGenerate, busy, compact }:
  { track: Track; onGenerate: () => void; busy: boolean; compact: boolean }) {
  const box = useRef<HTMLDivElement>(null);
  const regionsRef = useRef<Map<string, { play: () => void }>>(new Map());
  const [active, setActive] = useState<string | null>(null);

  useEffect(() => {
    let ws: any;
    (async () => {
      const WaveSurfer = (await import("wavesurfer.js")).default;
      const Regions = (await import("wavesurfer.js/dist/plugins/regions.esm.js")).default;
      ws = WaveSurfer.create({
        container: box.current!, url: track.audio_url,
        peaks: [track.waveform], duration: track.duration_sec,   // fără decodare: pornește instant
        height: compact ? 80 : 180, waveColor: "#8a8a85", progressColor: "#ffffff", cursorColor: "#ffe600",
      });
      const regions = ws.registerPlugin(Regions.create());
      track.hooks.forEach((h, i) => {
        const r = regions.addRegion({ start: h.start_sec, end: h.end_sec, color: COLORS[i],
                                      drag: false, resize: false, content: `Hook ${i + 1}` });
        regionsRef.current.set(h.hook_id, r);
      });
    })();
    return () => ws?.destroy();
  }, [track, compact]);

  const play = (id: string) => { setActive(id); regionsRef.current.get(id)?.play(); };

  return (
    <section className="mb-8">
      <h2 className="text-3xl font-semibold mb-3">{track.title}</h2>
      <div ref={box} className="rounded bg-neutral-900 p-2" />
      <div className="mt-4 grid grid-cols-3 gap-4">
        {track.hooks.map((h, i) => (
          <button key={h.hook_id} onClick={() => play(h.hook_id)}
            className={`rounded p-4 text-left text-xl ${active === h.hook_id ? "bg-yellow-300 text-black" : "bg-neutral-800"}`}>
            <span className="block text-4xl font-bold">{h.score}</span>
            Hook {i + 1} · {h.label} · {h.start_sec.toFixed(0)} s
            {!compact && <span className="block text-base opacity-80 mt-1">{h.reason}</span>}
          </button>
        ))}
      </div>
      {!compact && (
        <button onClick={onGenerate} disabled={busy}
          className="mt-6 rounded bg-yellow-300 px-8 py-4 text-2xl font-bold text-black disabled:opacity-50">
          {busy ? "Pornesc..." : "Generează 9 variante"}
        </button>
      )}
    </section>
  );
}
```

**Gata când:** Pe mock, parcurgi toate cele 3 stări fără reîncărcare, iar click pe Hook 1 pornește sunetul de la secunda 62.

4 ora 6–7

### Checkpoint 1

Arăți cele 3 stări pe mock pe ecranul mare (sau pe un monitor extern). Andrei verifică dacă se potrivesc cu demo script-ul. Ce nu e în script nu construiești.

**Gata când:** Andrei a parcurs cele 6 click-uri pe mock.

5 ora 7–10

### Grila, cardurile și dashboard-ul de rezultate

Dashboard-ul e slide-ul care vinde impactul (30% din notă): clipul câștigător, scorul mare, de ce a câștigat, cele 3 numere. Scris mare, contrast mare, fără detalii fine.

```
// components/VariantCard.tsx
"use client";
import { useRef } from "react";
import type { Variant } from "@/lib/types";

export default function VariantCard({ v, winner }: { v: Variant; winner: boolean }) {
  const ref = useRef<HTMLVideoElement>(null);
  const toggle = () => {
    const el = ref.current!;
    if (el.paused) { el.muted = false; el.currentTime = 0; el.play().catch(() => {}); } else el.pause();
  };
  return (
    <figure className={`rounded overflow-hidden bg-neutral-900 ${winner ? "ring-4 ring-yellow-300" : ""}`}>
      <video ref={ref} src={v.video_url} poster={v.thumb_url} playsInline preload="metadata"
             onClick={toggle} className="aspect-[9/16] w-full object-cover cursor-pointer" />
      <figcaption className="p-3">
        <div className="flex items-baseline justify-between">
          <span className="text-5xl font-bold">{v.score}</span>
          <span className="text-lg uppercase opacity-80">{v.hook_id} · {v.style}</span>
        </div>
        <p className="text-lg mt-1">{v.reason}</p>
      </figcaption>
    </figure>
  );
}
```

```
// components/VariantGrid.tsx
import type { Job, Results } from "@/lib/types";
import VariantCard from "./VariantCard";

export default function VariantGrid({ job, results }: { job: Job; results: Results | null }) {
  const list = results ? results.variants : job.variants;
  return (
    <section>
      {!results && (
        <div className="mb-4">
          <p className="text-2xl mb-2">Generez variantele: {job.done} din {job.total}</p>
          <div className="h-4 w-full rounded bg-neutral-800">
            <div className="h-4 rounded bg-yellow-300 transition-all" style={{ width: `${job.progress * 100}%` }} />
          </div>
        </div>
      )}
      <div className="grid grid-cols-3 lg:grid-cols-5 gap-4">
        {list.map((v) => <VariantCard key={v.variant_id} v={v} winner={v.variant_id === results?.winner_variant_id} />)}
      </div>
    </section>
  );
}
```

```
// components/WinnerPanel.tsx — slide-ul care vinde impactul
import type { Results } from "@/lib/types";

const PARTS = [["hook", "Hook", 30], ["length", "Durată", 25], ["cut_density", "Ritm", 25], ["caption", "Text", 20]] as const;

export default function WinnerPanel({ results }: { results: Results }) {
  const w = results.variants.find((v) => v.variant_id === results.winner_variant_id)!;
  const s = results.summary;
  const copy = () => navigator.clipboard.writeText(`${w.post_text} ${w.hashtags.map((h) => "#" + h).join(" ")}`).catch(() => {});
  return (
    <section className="mb-8 grid grid-cols-[minmax(0,1fr)_minmax(0,2fr)] gap-6 rounded bg-neutral-900 p-6">
      <video src={w.video_url} poster={w.thumb_url} controls playsInline className="aspect-[9/16] w-full rounded" />
      <div>
        <p className="text-xl opacity-80">Varianta câștigătoare</p>
        <p className="text-7xl font-bold">{w.score}<span className="text-3xl opacity-60"> /100</span></p>
        <p className="text-2xl mt-2">{results.explanation}</p>
        <div className="mt-4 space-y-2">
          {PARTS.map(([k, label, max]) => (
            <div key={k} className="flex items-center gap-3 text-xl">
              <span className="w-24">{label}</span>
              <div className="h-5 flex-1 rounded bg-neutral-800">
                <div className="h-5 rounded bg-yellow-300" style={{ width: `${(w.score_breakdown[k] / max) * 100}%` }} />
              </div>
              <span className="w-16 text-right">{w.score_breakdown[k]}/{max}</span>
            </div>
          ))}
        </div>
        <div className="mt-6 grid grid-cols-3 gap-4 text-center">
          <div><p className="text-5xl font-bold">{s.variants_generated}</p><p className="text-lg">variante</p></div>
          <div><p className="text-5xl font-bold">{Math.round(s.generation_sec)} s</p><p className="text-lg">generare</p></div>
          <div><p className="text-5xl font-bold">~{s.manual_hours_saved} h</p><p className="text-lg">montaj economisit (estimare)</p></div>
        </div>
        <div className="mt-6 flex gap-4">
          <a href={w.video_url} download className="rounded bg-yellow-300 px-6 py-3 text-xl font-bold text-black">Descarcă varianta</a>
          <button onClick={copy} className="rounded bg-neutral-700 px-6 py-3 text-xl">Copiază textul postării</button>
        </div>
      </div>
    </section>
  );
}
```

**Gata când:** Văzut de la 4 metri pe proiector, scorul, explicația și cele 3 numere se citesc fără efort.

6 ora 10–12

### Legarea la API-ul real și deploy public

Când Daniel îți dă URL-ul HTTPS, pui `NEXT_PUBLIC_USE_MOCK=0` local, încerci o piesă reală, apoi faci deploy pe Vercel. Link-ul public trebuie să fie viu la ora 12.

```
# o singură dată: cont Vercel legat de GitHub
npm i -g vercel
cd web && vercel            # Root Directory = web, framework detectat automat: Next.js
vercel env add NEXT_PUBLIC_API_URL production     # URL-ul HTTPS de la Daniel
vercel env add NEXT_PUBLIC_USE_MOCK production    # 0
vercel --prod               # sau push pe main, dacă ai legat repo-ul în dashboard-ul Vercel
# variabilele NEXT_PUBLIC_* se citesc la build: după ce le schimbi, mai faci un deploy
```

**Gata când:** Pe link-ul de Vercel, de pe telefonul altcuiva, încarci piesa demo și vezi hook-urile reale.

7 ora 12–13

### Checkpoint 2: primul demo complet

Andrei rulează scriptul cu cronometrul pe link-ul public. Tu notezi bug-urile de interfață care apar în script, maxim 5.

**Gata când:** Ai lista scurtă de bug-uri, ordonată după cât strică demo-ul.

8 ora 13–16

### Doar bug-urile din script

Repari strict lista. Verifici fluxul de rezervă: butonul „Folosește piesa demo” trebuie să ducă la rezultate în sub 5 secunde. Testezi și pe Wi-Fi-ul sălii, și pe hotspot de telefon.

**Gata când:** Fluxul live și cel de rezervă merg amândouă pe link-ul public.

9 ora 16–18

### Repetiție tehnică pe laptopul de scenă

Pe laptopul de pe care se prezintă: Chrome în fullscreen (F11), zoom la 125%, notificările oprite, fișierul piesei demo pe Desktop, tab-ul deja deschis. Rulezi demo-ul de 2 ori la rând. Andrei înregistrează videoul de backup cu ecranul tău.

**Gata când:** Două rulări la rând fără nicio eroare și videoul de backup e salvat local.

10 ora 18–24

### Feature freeze

Gata cu codul nou. Tu operezi laptopul în timpul pitch-ului dacă Andrei vorbește, deci repeți click-urile cu el. Nu mai faci deploy decât la cererea explicită a lui Andrei.

**Gata când:** Link-ul e verde la ora 22 și nimeni nu a mai atins codul după 18.

## Cele 6 click-uri pe care trebuie să le susțină interfața

| Click | Ce face | Ce trebuie să vadă juriul |
| --- | --- | --- |
| 1 | Alege piesa demo din zona de upload | „Caut hook-urile...” timp de câteva secunde, apoi waveform-ul. |
| 2 | Click pe Hook 1 | Piesa pornește exact din refren. Regiunea e evidențiată. |
| 3 | „Generează 9 variante” | Bara de progres și clipurile care apar unul câte unul. |
| 4 | Click pe un clip din grilă | Clipul vertical cu sunet, pornit din hook. |
| 5 | Scroll la câștigătoare (apare singură sus) | Scorul mare, barele, explicația, cele 3 numere. |
| 6 | „Descarcă varianta” sau „Copiază textul postării” | E gata de postat, azi. |

Scriptul final îl scrie Andrei în prima oră. Dacă se schimbă, ai versiunea lui ca referință, nu tabelul ăsta.

## Capcane de evitat

- **wavesurfer și SSR.** Îl încarci doar în `useEffect` cu `import()` dinamic, altfel Next.js crapă cu „window is not defined”.
- **Redare automată.** Browserele blochează sunetul fără click. Pornești sunetul doar din handler-ul de click, cum face `VariantCard`.
- **Variabilele `NEXT_PUBLIC_*` se citesc la build.** Le schimbi pe Vercel, apoi faci redeploy.
- **HTTPS.** Link-ul de Vercel nu poate chema un backend pe `http://`. Dacă vezi „mixed content” în consolă, îi ceri lui Daniel URL-ul HTTPS.
- **CORS.** Dacă vezi eroare de CORS, îi dai lui Daniel domeniul exact de Vercel.
- **Nu redenumi câmpuri din contract** și nu inventa câmpuri pe care backend-ul nu le trimite.
- **Proiectorul spală culorile.** Fundal aproape negru, text alb, galben doar pentru ce contează. Nimic sub 18px.
- **Codul doar în timpul evenimentului.** Fragmentele de aici sunt ghid de pornire, le scrii azi în repo.

## Dacă ceva crapă

### Backend-ul nu e gata la ora 10

Faci deploy cu `NEXT_PUBLIC_USE_MOCK=1` ca link-ul să fie viu, și treci pe real când e gata.

### Generarea e lentă pe scenă

Andrei vorbește peste bara de progres. Dacă depășește 60 s, „Piesă nouă” și apoi „Folosește piesa demo”.

### Wi-Fi-ul sălii cade

Hotspot de pe telefon. Dacă nici așa, Andrei pornește videoul de backup.

### Waveform-ul nu se încarcă

Butoanele de hook merg și fără el: arată scorul și eticheta. Nu repara pe scenă.

Handoff David · echipa Matrix · HACKSTAGE, 12–13 decembrie 2026 · rolurile și orarul vin din planul echipei.