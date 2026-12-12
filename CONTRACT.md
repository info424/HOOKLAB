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
