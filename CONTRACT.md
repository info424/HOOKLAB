# HOOKLAB — API contract (official copy)

Frozen at hour 1. After that, changes are **additive only** and announced in the team chat.
Source: identical section in `HOOKLAB handoff Daniel.md` and `HOOKLAB handoff David.md`.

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

---

## v2 additions (additive only, approved with the v2 plan)

Nothing above changes. Every new field is **optional**: a v1 client ignores it, a v1 response without it is
still valid. `score == sum(score_breakdown)` and the maxima 30/25/25/20 stay; the data model changes how points
are earned inside each part, never the maxima. New error codes: `BAD_VIDEO`, `BAD_CSV`.

| Metodă | Cale | Trimite | Primește |
| --- | --- | --- | --- |
| PATCH | `/api/tracks/{track_id}/variants/{variant_id}` | JSON `{"caption": "..."}` (1–120 caractere) | `200 Results`: varianta re-scorată și re-randată cu textul nou, lista re-sortată, `explanation` nouă |
| POST | `/api/tracks/{track_id}/video` | multipart: `file` (mp4 sau mov, max 100 MB, max 180 s), `rights` = `"1"` (obligatoriu) | `200 Track` cu `video` |
| PUT | `/api/tracks/{track_id}/video/segments` | JSON `{"segments": [{"segment_id": "v1", "start_sec": 3.0, "end_sec": 11.5}, ...]}`, fiecare 5–15 s | `200 Track` cu segmentele re-scorate |
| GET | `/api/model` | nimic | `200 ModelInfo` (modelul activ) |
| POST | `/api/model` | multipart: `file` (CSV, max 1 MB, max 500 rânduri) sau `sample` = `"1"` (fișierul exemplu) | `200 ModelInfo` |
| DELETE | `/api/model` | nimic | `200 ModelInfo` cu `kind: "default"` |
| POST | `/api/tracks/{track_id}/rescore` | nimic | `200 Results` re-scorate cu modelul activ, fără re-randare |

```
export type CaptionCriterion = {
  key: "curiosity" | "emotion" | "address" | "brevity" | "fit";
  label: string;        // română, ex. "Curiozitate cu un detaliu concret"
  points: number;       // întreg, 0..max
  max: number;          // implicit 6 / 4 / 3 / 4 / 3 (suma 20); modelul adaptat poate muta greutățile, suma rămâne 20
  evidence: "indirect" | "weak" | "assumption";  // cât de solidă e dovada pentru criteriu
};

export type CaptionAnalysis = {
  criteria: CaptionCriterion[];  // suma points == score_breakdown.caption
  reason: string;                // o propoziție în română
  source: "ai" | "rules";        // "rules" = scor euristic (fără LLM)
  edited: boolean;               // true dacă textul a fost scris de utilizator
};

// Variant primește opțional:
//   caption_analysis?: CaptionAnalysis
//   score_default?: number        // scorul aceleiași variante sub modelul implicit (pentru badge-ul de diferență)
//   video_segment_id?: string     // "v1" | "v2" | "v3" când clipul folosește video-ul utilizatorului

export type SegmentBreakdown = {
  motion: number;       // max 35
  change: number;       // max 25: schimbări de cadru
  quality: number;      // max 20: claritate și expunere
  opening: number;      // max 20: cât de puternic începe (primele 2 s)
};

export type VideoSegment = {
  segment_id: string;   // "v1" | "v2" | "v3", stabil; v1 se împerechează cu h1 etc.
  start_sec: number;
  end_sec: number;      // end_sec - start_sec între 5 și 15
  score: number;        // întreg 0–100 == suma din breakdown
  label: string;        // ex. "Mișcare intensă"
  reason: string;       // o propoziție în română
  breakdown: SegmentBreakdown;
};

export type TrackVideo = {
  video_url: string;      // URL absolut, proxy 720p
  duration_sec: number;
  filmstrip_url: string;  // URL absolut, jpg sprite cu cadre pe orizontală
  filmstrip_frames: number;
  activity: number[];     // EXACT 400 valori între 0 și 1
  segments: VideoSegment[]; // EXACT 3, mereu în ordinea v1, v2, v3 (id-uri stabile). La propunere v1 e cel mai bun;
                            // după ce utilizatorul trage o regiune, ordinea și id-urile NU se schimbă (v1 rămâne pereche cu h1).
};

// Track primește opțional: video?: TrackVideo | null

export type ModelInfo = {
  kind: "default" | "adapted";
  n_videos: number;       // rânduri folosite din CSV (0 pentru implicit)
  confidence: number;     // 0–1, n / (n + 10)
  changes: string[];      // propoziții în română, ce s-a mutat față de implicit
  sample: boolean;        // true când datele sunt fișierul exemplu (date inventate)
};

// Results primește opțional: model?: ModelInfo
```

Template CSV (antet, ordinea nu contează; `,` sau `;`; zecimale cu `.` sau `,`):
obligatorii `variant_id, caption_text, duration_sec, views, avg_watch_seconds, completion_rate`;
opționale `platform, posted_at, checked_at, likes, comments, shares, saves, skip_3s_rate, cuts_per_sec,
retention_points` (`"0:100;3:72;6:51"`).

---

## Beach Please Wrapped (additive only, approved 2026-12-12)

Nothing above changes. `Job` gains an optional `wrapped_id`; the error codes gain `BAD_INPUT`.
`wrapped_id = "demo"` always exists, served from `cache/demo/wrapped.json`, like `track_id = "demo"`.

| Metodă | Cale | Trimite | Primește |
| --- | --- | --- | --- |
| GET | `/api/wrapped/lineup` | nimic | `200 Lineup` |
| POST | `/api/wrapped` | JSON `WrappedRequest` | `202 Job` cu `wrapped_id`, `total: 1` (sau un job deja `done` pentru demo / sub încărcare mare) |
| GET | `/api/jobs/{job_id}` | nimic, poll la 1 s | `200 Job` (existent) |
| GET | `/api/wrapped/{wrapped_id}` | nimic | `200 Wrapped`, sau `409 NOT_READY`, sau `404 NOT_FOUND` |

`POST /api/wrapped` cu mai puțin de 3 sau peste 12 `set_ids`, un `set_id` necunoscut, sau un nickname de altă lungime
decât 2–20 caractere / cu `@` / cu cifre de telefon → `400 BAD_INPUT`.

```
export type FestivalSet = {
  set_id: string;        // "d1-main-1"
  day: string;           // "Vineri" | "Sâmbătă" | "Duminică"
  stage: string;         // "Main Stage" | "Beach Stage" | "Arena"
  artist: string;        // doar text; fără poze cu artiști în UI
  start: string;         // "23:30" (ora locală, poate trece de miezul nopții)
  end: string;           // "01:00"
  duration_min: number;
};
export type Lineup = { festival: string; edition: string; sets: FestivalSet[] };   // edition conține "date de test"

export type WrappedRequest = {
  nickname: string;      // 2–20 caractere, fără email / telefon
  set_ids: string[];     // min 3, max 12
  track_id: string;      // "demo"
  hook_id?: string;      // implicit hook-ul câștigător (h1)
};

export type WrappedStats = {
  sets_seen: number; nights: number;
  minutes_live: number;  // suma duratelor
  top_stage: string; latest_end: string; top_day: string;
};

export type WrappedSlide = {
  kind: "count" | "hours" | "stage" | "persona";
  big: string; line: string;
  color: string;         // hex, fundalul slide-ului
};

export type Wrapped = {
  wrapped_id: string;    // "w_3f9a1c" sau "demo"
  nickname: string;
  stats: WrappedStats;
  persona: { name: string; line: string };
  slides: WrappedSlide[];                     // EXACT 4
  video_url: string;     // mp4 720x1280, 15 s, H.264 + AAC, sunetul din hook
  thumb_url: string;     // jpg 360x640
  duration_sec: number;
  share_text: string;
  hashtags: string[];    // fără "#", max 5
  hook: { track_id: string; hook_id: string; start_sec: number; end_sec: number };
  ai_label: string;      // "Generat cu AI · HOOKLAB"
};

// Job primește opțional: wrapped_id?: string
```
