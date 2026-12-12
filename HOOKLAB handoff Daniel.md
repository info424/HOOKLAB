Daniel · backend și pipeline-ul AI · echipa Matrix, HACKSTAGE

# De la piesă la 9 clipuri scorate, în sub un minut

Tu deții motorul: primești o piesă, găsești 3 hook-uri, randezi câte 3 variante verticale din fiecare, le dai un scor pe care îl poți explica și ții un cache care salvează demo-ul dacă orice altceva cade.

## La ora 18 din 24 trebuie să existe

1. API public pe HTTPS care respectă contractul de mai jos, verde de la ora 12.
2. Detecție de 3 hook-uri care sună bine pe piesa demo.
3. 9 variante mp4 generate live, ideal sub 60 s.
4. Scor euristic explicabil și explicația câștigătoarei.
5. `track_id = demo` servit din cache, în git, care merge fără internet.

[Orar](#orar) [Tehnologii](#stack) [Structură](#structura) [Contract API](#contract) [Pas cu pas](#pasi) [Capcane](#capcane) [Plan B](#plan-b)

## Orarul tău pe 24 de ore

0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 22 23

Setup + contract

Detecție hook

Randare ffmpeg

Check 1

Scor + texte + joburi

Deploy Railway

Check 2

Cache demo + bug-uri

Rezistență

Freeze, sprijin repetiții

Somn

Aliniat la planul echipei. Blocurile închise la culoare sunt momentele în care toată echipa se oprește.

## Tehnologiile

| Ce | Alegere | De ce |
| --- | --- | --- |
| Limbaj | Python 3.12 | librosa și ffmpeg merg direct, fără bătăi de cap. |
| API | FastAPI + Uvicorn + python-multipart | Upload de fișiere și JSON în câteva rânduri, documentație automată la `/docs`. |
| Audio | librosa, soundfile, numpy | Energie, onset, chroma, beat tracking, totul gata făcut. |
| Video | ffmpeg 6/7 din linia de comandă | Tăiere, concatenare, text ars, H.264 vertical. Rapid pe CPU. |
| AI pentru text | Claude prin SDK-ul `anthropic`, modelul `claude-opus-5-5` | Un apel per piesă, ieșire JSON garantată. Șabloane dacă pică. |
| Joburi | Thread + ThreadPoolExecutor în memorie | Fără Redis, fără Celery. Pentru 24h e suficient. |
| Stocare | Fișiere pe disc în `data/`, JSON | Fără bază de date. Cache-ul demo stă în git. |
| Deploy | Docker pe Railway; plan B tunel cloudflared | ffmpeg în imagine, HTTPS din prima. |

Ce instalezi tu: `python3.12`, `ffmpeg`, Docker (doar dacă testezi imaginea local), Railway CLI (vine prin npm), opțional `cloudflared`. Contul Railway și cheia Anthropic se verifică la ora 0, nu la ora 10.

## Structura repo-ului

```
hooklab/
  CONTRACT.md            # copia contractului de mai jos
  api/
    Dockerfile
    requirements.txt
    app/
      main.py            # FastAPI: rute, CORS, /media
      models.py          # Pydantic, oglinda exactă a contractului
      store.py           # căi pe disc, URL-uri absolute, citire/scriere JSON
      hooks.py           # detecția hook-urilor (librosa)
      variants.py        # tăieturi + randare (ffmpeg)
      scoring.py         # scorul euristic explicabil
      captions.py        # texte cu Claude, plus fallback pe șabloane
      jobs.py            # joburi în memorie + ThreadPoolExecutor
      freeze.py          # copiază un track gata făcut în cache/demo
    assets/broll/        # 15–20 clipuri verticale filmate de echipă (le aduce Andrei)
    assets/fonts/Inter-Bold.ttf
    cache/demo/          # INTRĂ în git: track.json, results.json, mp3, mp4, jpg
    data/                # generat la rulare, NU intră în git
  web/                   # al lui David
```

Un singur repo, branch-uri scurte `daniel/hooks`, `daniel/render` și merge în `main` la fiecare pas terminat. `main` trebuie să pornească oricând.

## Contractul de API, identic în documentul lui Daniel și al lui David

Tu implementezi asta. Dacă ai nevoie să schimbi ceva, adaugi câmpuri noi, nu redenumești și nu ștergi, și îi spui lui David pe loc. Contractul se citește cu voce tare la ora 0 și se îngheață la ora 1. Orice schimbare după aceea e doar **aditivă** și se anunță în grupul echipei. Copia oficială stă în repo la `CONTRACT.md`.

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

### Setup, repo și contractul bătut în cuie

Toți trei la masă. Citiți contractul de mai jos cu voce tare, schimbați acum ce e de schimbat, apoi îl puneți în `CONTRACT.md` și nu-l mai atingeți. Tu instalezi mediul și pornești un `/api/health` gol.

```
# o singură dată, la ora 0 (Andrei creează repo-ul "hooklab" pe GitHub și vă dă acces)
git clone git@github.com:<org-sau-user>/hooklab.git && cd hooklab
mkdir -p api/app api/assets/broll api/assets/fonts api/cache/demo api/data
cd api
python3.12 -m venv .venv && source .venv/bin/activate
ffmpeg -version            # trebuie 6.x sau 7.x. Lipsă? macOS: brew install ffmpeg | Ubuntu: sudo apt install ffmpeg
pip install fastapi "uvicorn[standard]" python-multipart librosa soundfile numpy anthropic pydantic
pip freeze > requirements.txt   # fixați versiunile pe loc, nu le mai schimbați azi
echo "data/" >> ../.gitignore && echo ".venv/" >> ../.gitignore && echo ".env" >> ../.gitignore
# fontul pentru caption: Inter Bold de pe fonts.google.com (licență OFL) -> assets/fonts/Inter-Bold.ttf
export ANTHROPIC_API_KEY=...    # cheia echipei; nu o puneți niciodată în git
uvicorn app.main:app --reload --port 8000
```

**Gata când:** `curl localhost:8000/api/health` răspunde `{"status":"ok"}` și contractul e în repo.

2 ora 1–3

### Detecția hook-urilor pe piesa demo

Scrii `store.py`, `hooks.py` și ruta `POST /api/tracks`. Algoritmul e simplu și explicabil: ferestre de 12 s cu pas de 1 s, scor = 45% energie + 25% densitate de lovituri + 30% repetiție (refrenul revine). Iei top 3 fără suprapuneri și aliniezi începutul pe cel mai apropiat beat.

```
# app/store.py
import json, os, shutil
from pathlib import Path
DATA = Path("data"); DATA.mkdir(exist_ok=True)
CACHE = Path("cache/demo")
BASE = os.getenv("PUBLIC_BASE_URL", "http://localhost:8000").rstrip("/")

def track_dir(tid):
    d = DATA / tid; d.mkdir(parents=True, exist_ok=True); return d
def save(tid, name, obj):
    (track_dir(tid) / name).write_text(json.dumps(obj, ensure_ascii=False))
def load(tid, name):
    p = DATA / tid / name
    return json.loads(p.read_text()) if p.exists() else None
def with_urls(o):                       # transformă "/media/..." în URL absolut, recursiv; scoate câmpurile interne
    if isinstance(o, dict):
        return {k: with_urls(v) for k, v in o.items() if k not in ("beats", "notes")}
    if isinstance(o, list): return [with_urls(x) for x in o]
    if isinstance(o, str) and o.startswith("/media/"): return BASE + o
    return o
def track_json(tid): return with_urls(load(tid, "track.json"))
def install_demo():
    if CACHE.exists():
        shutil.copytree(CACHE, DATA / "demo", dirs_exist_ok=True)
```

```
# app/hooks.py
import numpy as np, librosa

HOP = 512
def _norm(a):
    a = np.asarray(a, dtype=float)
    return (a - a.min()) / (a.max() - a.min() + 1e-9)

def analyze(wav_path, track_id, title, notes="", win=12.0, step=1.0):
    y, sr = librosa.load(str(wav_path), sr=22050, mono=True)
    dur = len(y) / sr
    fps = sr / HOP
    rms = librosa.feature.rms(y=y, hop_length=HOP)[0]
    onset = librosa.onset.onset_strength(y=y, sr=sr, hop_length=HOP)
    chroma = librosa.feature.chroma_stft(y=y, sr=sr, hop_length=HOP)
    tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr, hop_length=HOP)
    bpm = float(np.atleast_1d(tempo)[0])
    beats = librosa.frames_to_time(beat_frames, sr=sr, hop_length=HOP)

    starts = np.arange(0, max(dur - win, 1), step)
    sl = lambda f, t: f[..., int(t * fps):int((t + win) * fps)]
    E = _norm([sl(rms, t).mean() for t in starts])          # energie
    O = _norm([sl(onset, t).mean() for t in starts])        # densitate de lovituri
    C = np.array([sl(chroma, t).mean(axis=1) for t in starts])
    C = C / (np.linalg.norm(C, axis=1, keepdims=True) + 1e-9)
    sim = C @ C.T
    far = np.abs(starts[:, None] - starts[None, :]) > 20     # doar repetiții depărtate în timp
    R = _norm(((sim > 0.92) & far).sum(axis=1))              # cât de des revine secțiunea = refren
    S = 0.45 * E + 0.25 * O + 0.30 * R

    picked = []
    for i in np.argsort(-S):                                  # greedy, fără suprapuneri
        if all(abs(starts[i] - starts[j]) >= win for j in picked):
            picked.append(i)
        if len(picked) == 3:
            break
    out = []
    for rank, i in enumerate(picked, 1):
        t0 = float(beats[np.argmin(np.abs(beats - starts[i]))]) if len(beats) else float(starts[i])
        label = "Refren" if R[i] > 0.6 else ("Drop" if O[i] > 0.7 else "Vers puternic")
        reason = {"Refren": "Energie mare și se repetă de mai multe ori în piesă.",
                  "Drop": "Densitate mare de lovituri, intrare puternică.",
                  "Vers puternic": "Energie peste media piesei, intrare clară."}[label]
        out.append({"hook_id": f"h{rank}", "start_sec": round(t0, 2), "end_sec": round(min(t0 + win, dur), 2),
                    "score": int(round(100 * S[i] / (S.max() + 1e-9))), "label": label, "reason": reason})

    bins = np.array_split(np.abs(y), 400)
    wave = _norm([b.max() if len(b) else 0 for b in bins])
    return {"track_id": track_id, "title": title, "notes": notes, "duration_sec": round(dur, 2),
            "bpm": round(bpm), "audio_url": f"/media/{track_id}/audio.mp3",
            "waveform": [round(float(v), 3) for v in wave], "hooks": out,
            "beats": [round(float(b), 3) for b in beats]}    # intern; frontend-ul îl ignoră
```

**Gata când:** Pe piesa lui Andrei, cele 3 hook-uri returnate sună a hook-uri când le asculți (Andrei confirmă). Răspunsul are exact 400 valori în `waveform` și vine în sub 20 s.

3 ora 3–6

### Randarea variantelor cu ffmpeg

Pentru fiecare hook, 3 stiluri: **lyric** (15 s, tăietură la 8 beat-uri, text jos), **punch** (9 s, tăieturi pe fiecare beat la început, text sus), **pov** (12 s, la 4 beat-uri). Videoul e b-roll filmat de echipă, tăiat pe beat-urile piesei, cu sunetul pornind direct din hook. Fără modele antrenate, fără generare de chipuri sau voci.

```
# app/variants.py
import random, subprocess, textwrap, tempfile
from pathlib import Path
BROLL = sorted(Path("assets/broll").glob("*.mp4"))
FONT = "assets/fonts/Inter-Bold.ttf"
STYLES = {                      # durata clipului și câte beat-uri între tăieturi
    "lyric": {"length": 15.0, "every": [8]},
    "punch": {"length": 9.0,  "every": [1, 1, 1, 1, 2]},   # primele 4 tăieturi pe fiecare beat, apoi la 2
    "pov":   {"length": 12.0, "every": [4]},
}

def ff(*args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], check=True)

def cut_points(beats, start, length, every):
    pts, i, k = [0.0], 0, 0
    rel = [b - start for b in beats if start <= b < start + length]
    while True:
        i += every[min(k, len(every) - 1)]; k += 1
        if i >= len(rel): break
        pts.append(rel[i])
    return pts + [length]

def render(track_dir, hook, beats, style, caption, seed=0):
    cfg = STYLES[style]
    pts = cut_points(beats, hook["start_sec"], cfg["length"], cfg["every"])
    rnd = random.Random(f"{hook['hook_id']}-{style}-{seed}")
    out = Path(track_dir) / f"{hook['hook_id']}-{style}.mp4"
    with tempfile.TemporaryDirectory() as tmp:
        parts = []
        for n, (a, b) in enumerate(zip(pts, pts[1:])):
            clip = rnd.choice(BROLL)
            p = f"{tmp}/c{n}.mp4"
            ff("-ss", f"{rnd.uniform(0, 3):.2f}", "-t", f"{b - a:.3f}", "-i", str(clip), "-an",
               "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,fps=30",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", p)
            parts.append(p)
        Path(f"{tmp}/list.txt").write_text("".join(f"file '{p}'\n" for p in parts))
        ff("-f", "concat", "-safe", "0", "-i", f"{tmp}/list.txt", "-c", "copy", f"{tmp}/v.mp4")
        Path(f"{tmp}/cap.txt").write_text("\n".join(textwrap.wrap(caption, 20)))  # textfile = fără escaping
        y = "h*0.70" if style != "punch" else "h*0.12"
        ff("-i", f"{tmp}/v.mp4", "-ss", str(hook["start_sec"]), "-t", str(cfg["length"]),
           "-i", str(Path(track_dir) / "track.wav"), "-map", "0:v", "-map", "1:a",
           "-vf", f"drawtext=fontfile={FONT}:textfile={tmp}/cap.txt:fontsize=54:fontcolor=white:"
                  f"borderw=5:bordercolor=black:line_spacing=10:x=(w-text_w)/2:y={y}",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-c:a", "aac", "-b:a", "160k",
           "-shortest", "-movflags", "+faststart", str(out))
    ff("-ss", "0.5", "-i", str(out), "-frames:v", "1", "-vf", "scale=360:640", str(out.with_suffix(".jpg")))
    return out, len(pts) - 1, cfg["length"]
```

Începe cu un singur stil pe un singur hook, din terminal, până arată bine pe telefon. Abia apoi cele 9.

**Gata când:** Ai 9 fișiere mp4 verticale care pornesc cu hook-ul, cu textul lizibil, și se deschid pe telefon. Ai cronometrat cât durează toate 9.

4 ora 6–7

### Checkpoint 1: e fezabil live?

Spui echipei un singur număr: secunde pentru 9 variante. Ținta e sub 60 s. Între 60 și 120 s: scazi la 2 stiluri sau tai `-preset ultrafast`. Peste 120 s: pe scenă mergem pe cache și Andrei spune asta deschis. Decizia o ia Andrei.

**Gata când:** Echipa știe dacă generarea pe scenă e live sau din cache.

5 ora 7–9

### Scorul, textele cu Claude și joburile

Scorul e o euristică cu 4 componente (hook 30, durată 25, ritm 25, text 20) pe care o poți explica juriului în două propoziții. Textele vin dintr-un singur apel la Claude (`claude-opus-5-5`, efort `low`, ieșire JSON structurată), cu șabloane fixe dacă apelul cade. Am activat și `fallbacks` pe server: dacă modelul refuză cererea, API-ul o reia singur pe alt model în același apel. Joburile rulează într-un thread, câte 3 randări în paralel.

```
# app/scoring.py — euristic, explicabil, același pentru toți. Nu e "views prezise".
def _band(x, lo, hi, full, slope):
    if lo <= x <= hi: return full
    return max(0, round(full - slope * min(abs(x - lo), abs(x - hi))))

def score(hook, n_cuts, length, caption, hook_offset=0.0):
    b = {
        "hook": round(0.30 * hook["score"]) if hook_offset <= 1.0 else round(0.15 * hook["score"]),
        "length": _band(length, 7, 15, 25, 3),
        "cut_density": _band(n_cuts / length, 0.5, 1.5, 25, 20),
        "caption": 20 if 3 <= len(caption.split()) <= 8 else (12 if len(caption.split()) <= 12 else 5),
    }
    total = sum(b.values())
    parts = {"hook": "hook puternic din prima secundă", "length": "durată potrivită",
             "cut_density": "tăieturi pe ritm", "caption": "text scurt"}
    best = [parts[k] for k, v in sorted(b.items(), key=lambda kv: -kv[1] / {"hook":30,"length":25,"cut_density":25,"caption":20}[kv[0]])[:2]]
    return total, b, f"Puncte forte: {best[0]} și {best[1]}."

def explain(winner, others):
    w = winner["score_breakdown"]
    gap = winner["score"] - others[0]["score"] if others else 0
    return (f"Varianta {winner['variant_id']} a câștigat cu {winner['score']} de puncte, cu {gap} peste următoarea. "
            f"Hook {w['hook']}/30, durată {w['length']}/25, ritm de tăiere {w['cut_density']}/25, text {w['caption']}/20. "
            f"Asta e varianta pe care o postezi prima.")
```

```
# app/captions.py — un singur apel Claude pentru toate cele 9 texte, cu fallback garantat
import json, anthropic

client = anthropic.Anthropic(timeout=30.0, max_retries=1)   # citește ANTHROPIC_API_KEY din mediu
MODEL = "claude-opus-5-5"

ITEM = {"type": "object", "additionalProperties": False,
        "required": ["hook_id", "style", "caption", "post_text", "hashtags"],
        "properties": {"hook_id": {"type": "string"}, "style": {"type": "string"},
                       "caption": {"type": "string"}, "post_text": {"type": "string"},
                       "hashtags": {"type": "array", "items": {"type": "string"}}}}
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["items"],
          "properties": {"items": {"type": "array", "items": ITEM}}}

STYLE_HINT = {"lyric": "versul sau ideea refrenului, ca un subtitlu",
              "punch": "o replică scurtă și amuzantă, ca un meme",
              "pov": "începe cu 'POV:' și descrie o situație în care asculți piesa"}

def template(track, hook_ids):
    t = {"lyric": f"{track['title']}", "punch": "când intră partea asta", "pov": "POV: o ai în cap toată ziua"}
    return [{"hook_id": h, "style": s, "caption": t[s], "post_text": f"{track['title']}, pune-o pe repeat.",
             "hashtags": ["muzicaromaneasca", "fyp", "newmusic"]} for h in hook_ids for s in t]

def make(track, hook_ids):
    hooks = [h for h in track["hooks"] if h["hook_id"] in hook_ids]
    prompt = (
        "Scrii texte pentru clipuri TikTok/Reels de 9–15 secunde care promovează o piesă nouă.\n"
        f"Piesa: {track['title']}, {track['bpm']} BPM. Note de la artist: {track.get('notes') or 'fără'}.\n"
        f"Hook-uri: {json.dumps([{k: h[k] for k in ('hook_id', 'label', 'start_sec')} for h in hooks], ensure_ascii=False)}\n"
        "Pentru FIECARE hook și FIECARE stil (lyric, punch, pov) dă un obiect cu: caption (3–8 cuvinte, "
        "în română, fără emoji, textul ars pe video), post_text (o propoziție), hashtags (max 5, fără #). "
        f"Stiluri: {json.dumps(STYLE_HINT, ensure_ascii=False)}. Nu menționa și nu imita niciun artist real."
    )
    try:
        resp = client.beta.messages.create(
            model=MODEL, max_tokens=4000,
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",   # refuz => alt model, același apel
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
            messages=[{"role": "user", "content": prompt}],
        )
        if resp.stop_reason == "refusal":
            return template(track, hook_ids)
        items = json.loads(next(b.text for b in resp.content if b.type == "text"))["items"]
        got = {(i["hook_id"], i["style"]) for i in items}
        need = {(h, s) for h in hook_ids for s in STYLE_HINT}
        return items if need <= got else template(track, hook_ids)
    except Exception:
        return template(track, hook_ids)      # demo-ul nu are voie să depindă de rețea
```

```
# app/jobs.py
import time, uuid, threading
from concurrent.futures import ThreadPoolExecutor
from . import store, variants, scoring, captions

POOL = ThreadPoolExecutor(max_workers=3)   # 3 randări în paralel; urcă la 4 dacă laptopul/serverul duce
JOBS: dict[str, dict] = {}
LOCK = threading.Lock()

def get(jid): return JOBS.get(jid)

def start(track, hook_ids):
    jid = "j_" + uuid.uuid4().hex[:4]
    if track["track_id"] == "demo":
        r = store.with_urls(store.load("demo", "results.json"))
        JOBS[jid] = {"job_id": jid, "track_id": "demo", "status": "done", "progress": 1.0,
                     "done": len(r["variants"]), "total": len(r["variants"]), "variants": r["variants"], "error": None}
        return JOBS[jid]
    JOBS[jid] = {"job_id": jid, "track_id": track["track_id"], "status": "queued", "progress": 0.0,
                 "done": 0, "total": len(hook_ids) * 3, "variants": [], "error": None}
    threading.Thread(target=_run, args=(jid, track, hook_ids), daemon=True).start()
    return JOBS[jid]

def _run(jid, track, hook_ids):
    job, t0 = JOBS[jid], time.time()
    job["status"] = "running"
    try:
        texts = {(c["hook_id"], c["style"]): c for c in captions.make(track, hook_ids)}
        d = store.track_dir(track["track_id"])
        def one(hook, style):
            c = texts[(hook["hook_id"], style)]
            path, n_cuts, length = variants.render(d, hook, track["beats"], style, c["caption"])
            total, br, reason = scoring.score(hook, n_cuts, length, c["caption"])
            v = {"variant_id": f"{hook['hook_id']}-{style}", "hook_id": hook["hook_id"], "style": style,
                 "video_url": f"/media/{track['track_id']}/{path.name}",
                 "thumb_url": f"/media/{track['track_id']}/{path.with_suffix('.jpg').name}",
                 "duration_sec": length, "caption": c["caption"], "post_text": c["post_text"],
                 "hashtags": c["hashtags"][:5], "score": total, "score_breakdown": br, "reason": reason}
            with LOCK:
                job["variants"].append(store.with_urls(v)); job["done"] += 1
                job["progress"] = round(job["done"] / job["total"], 2)
            return v
        hooks = [h for h in track["hooks"] if h["hook_id"] in hook_ids]
        futs = [POOL.submit(one, h, s) for h in hooks for s in ("punch", "pov", "lyric")]
        vs = sorted((f.result() for f in futs), key=lambda v: -v["score"])
        res = {"track_id": track["track_id"], "winner_variant_id": vs[0]["variant_id"], "variants": vs,
               "summary": {"variants_generated": len(vs), "best_score": vs[0]["score"],
                           "avg_score": round(sum(v["score"] for v in vs) / len(vs)),
                           "generation_sec": round(time.time() - t0, 1),
                           "manual_hours_saved": round(len(vs) * 40 / 60, 1)},
               "explanation": scoring.explain(vs[0], vs[1:])}
        store.save(track["track_id"], "results.json", res)
        job["status"] = "done"
    except Exception as e:
        job["status"], job["error"] = "failed", f"PIPELINE_FAILED: {e}"
```

**Gata când:** Fluxul complet merge din terminal (comenzile de test de mai jos), iar fără `ANTHROPIC_API_KEY` tot iese un rezultat, cu textele din șablon.

6 ora 9–12

### Rutele finale, Docker și deploy public

Pui `main.py` în forma finală, construiești imaginea și o urci pe Railway. Îi dai lui David URL-ul HTTPS cel târziu la ora 11, ca el să fie live la 12.

```
# app/main.py
import os, uuid, shutil, subprocess
from fastapi import FastAPI, UploadFile, File, Form, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from . import store, hooks, jobs

app = FastAPI(title="HOOKLAB")
app.add_middleware(CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:3000").split(","),
    allow_methods=["*"], allow_headers=["*"])
store.install_demo()                       # copiază cache/demo în data/demo la pornire
app.mount("/media", StaticFiles(directory=store.DATA), name="media")

def err(status, code, msg):
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": msg}})

@app.get("/api/health")
def health():
    return {"status": "ok"}

@app.post("/api/tracks")
async def create_track(file: UploadFile = File(...), title: str = Form(""), notes: str = Form("")):
    if os.getenv("DEMO_MODE") == "cache":
        return store.track_json("demo")      # plasa de siguranță pentru scenă
    raw = await file.read()
    if len(raw) > 20 * 1024 * 1024:
        return err(413, "TOO_LARGE", "Fișierul are peste 20 MB.")
    tid = "t_" + uuid.uuid4().hex[:6]
    d = store.track_dir(tid)
    src = d / ("upload" + os.path.splitext(file.filename or ".mp3")[1])
    src.write_bytes(raw)
    try:
        subprocess.run(["ffmpeg", "-y", "-i", str(src), "-ac", "1", "-ar", "22050", str(d / "track.wav")], check=True, capture_output=True)
        subprocess.run(["ffmpeg", "-y", "-i", str(src), "-b:a", "192k", str(d / "audio.mp3")], check=True, capture_output=True)
    except subprocess.CalledProcessError:
        return err(400, "BAD_AUDIO", "Nu pot citi fișierul audio.")
    track = hooks.analyze(d / "track.wav", tid, title or (file.filename or "Piesă fără titlu"), notes)
    store.save(tid, "track.json", track)
    return store.with_urls(track)

@app.get("/api/tracks/{tid}")
def get_track(tid: str):
    t = store.load(tid, "track.json")
    return store.with_urls(t) if t else err(404, "NOT_FOUND", "Track inexistent.")

@app.post("/api/tracks/{tid}/variants", status_code=202)
def start_variants(tid: str, body: dict | None = None):
    t = store.load(tid, "track.json")
    if not t:
        return err(404, "NOT_FOUND", "Track inexistent.")
    hook_ids = (body or {}).get("hook_ids") or [h["hook_id"] for h in t["hooks"]]
    return jobs.start(t, hook_ids)            # pentru "demo" întoarce direct un job "done"

@app.get("/api/jobs/{jid}")
def get_job(jid: str):
    j = jobs.get(jid)
    return j if j else err(404, "NOT_FOUND", "Job inexistent.")

@app.get("/api/tracks/{tid}/results")
def get_results(tid: str):
    r = store.load(tid, "results.json")
    return store.with_urls(r) if r else err(409, "NOT_READY", "Variantele nu sunt gata.")
```

```
# api/Dockerfile
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libsndfile1 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}
```

```
# din folderul api/
npm i -g @railway/cli
railway login
railway init                     # proiect nou "hooklab-api"
railway up                       # construiește din Dockerfile
railway domain                   # îți dă https://hooklab-api-xxxx.up.railway.app
railway variables --set "ANTHROPIC_API_KEY=..." \
  --set "PUBLIC_BASE_URL=https://hooklab-api-xxxx.up.railway.app" \
  --set "CORS_ORIGINS=https://hooklab.vercel.app,http://localhost:3000"
curl https://hooklab-api-xxxx.up.railway.app/api/health

# plan B dacă Railway nu merge în 30 de minute: tunel HTTPS de pe laptopul tău
cloudflared tunnel --url http://localhost:8000
```

Testează exact cum o va face frontend-ul:

```
curl -s localhost:8000/api/health
curl -s -F "file=@demo.mp3" -F "title=Piesa demo" -F "notes=versurile refrenului..." localhost:8000/api/tracks | python -m json.tool | head -40
curl -s -X POST -H "Content-Type: application/json" -d '{}' localhost:8000/api/tracks/t_8f3a1c/variants
watch -n1 'curl -s localhost:8000/api/jobs/j_41c2 | python -c "import sys,json; j=json.load(sys.stdin); print(j[\"status\"], j[\"done\"], \"/\", j[\"total\"])"'
curl -s localhost:8000/api/tracks/t_8f3a1c/results | python -m json.tool | head -30
```

**Gata când:** `https://.../api/health` e verde, iar David a încărcat o piesă din aplicația de pe Vercel și a văzut hook-urile.

7 ora 12–13

### Checkpoint 2: primul demo de la cap la coadă

Andrei rulează demo script-ul cu cronometrul. Tu notezi doar erorile de backend care apar în script. Nimic în afara scriptului nu intră pe lista de bug-uri.

**Gata când:** Ai lista ta de bug-uri, maxim 5, ordonată după cât strică demo-ul.

8 ora 13–16

### Cache-ul de fallback (obligatoriu) și bug-urile din script

Rulezi pipeline-ul pe piesa demo, verifici cu Andrei că varianta câștigătoare arată bine, apoi o îngheți ca `demo`. Cache-ul intră în git și în imaginea Docker, deci supraviețuiește oricărei reporniri.

```
# app/freeze.py   rulare: python -m app.freeze t_8f3a1c
import sys, json, shutil
from pathlib import Path
src, dst = Path("data") / sys.argv[1], Path("cache/demo")
shutil.rmtree(dst, ignore_errors=True); dst.mkdir(parents=True)
for f in src.iterdir():
    if f.suffix in (".json", ".mp3", ".mp4", ".jpg", ".wav"):
        shutil.copy(f, dst / f.name)
for name in ("track.json", "results.json"):
    p = dst / name
    p.write_text(p.read_text().replace(f"/media/{sys.argv[1]}/", "/media/demo/")
                              .replace(f'"{sys.argv[1]}"', '"demo"'))
print("cache/demo gata. Fă commit la el.")
```

Plasa de siguranță pentru scenă: `railway variables --set DEMO_MODE=cache` face ca orice upload să întoarcă piesa demo. Se folosește doar dacă pipeline-ul live cade, și Andrei spune asta pe scenă.

**Gata când:** `GET /api/tracks/demo` și `/results` merg cu Wi-Fi-ul oprit pe laptopul tău (rulând local), și pe Railway după un redeploy.

9 ora 16–18

### Rezistență: alte piese, erori clare, loguri

Încearcă 2 piese diferite (una scurtă, una wav). Verifică mesajele de eroare pentru fișier greșit și fișier prea mare. Lasă `railway logs` deschis. Nu adăuga funcționalități.

**Gata când:** Nicio eroare nu lasă frontend-ul blocat: orice job ajunge în `done` sau `failed`.

10 ora 18–24

### Feature freeze

Gata cu codul nou. Nu mai faci deploy decât dacă Andrei cere explicit un fix de o linie. Ajuți la repetiții: răspunzi la întrebările tehnice din Q&A (cum se detectează hook-ul, cum se calculează scorul, cât costă o rulare). Dormi pe tura ta.

**Gata când:** Serverul e verde la ora 22 și nimeni nu a mai atins codul după 18.

## Capcane de evitat

- **Vocea și imaginea artiștilor reali (art. 9.2).** Folosim doar piesa adusă de Andrei, cu acordul autorului, și b-roll filmat de noi. Nu generăm voci, chipuri sau stiluri imitate. În prompt îi spui lui Claude explicit să nu imite artiști.
- **Codul doar în timpul evenimentului.** Fragmentele din pagina asta sunt un ghid de pornire, le scrii și le adaptezi azi în repo.
- **Cheia API nu intră în git.** Doar în `export` local și în variabilele Railway.
- **ffmpeg și caractere speciale în text.** Folosește `textfile=`, nu `text=`, altfel diacriticele, ghilimelele și „:” sparg filtrul. Fontul trebuie să aibă diacritice (Inter le are).
- **librosa și mp3.** Convertește mereu întâi la wav cu ffmpeg, cum face ruta. Evită surprizele de decodare.
- **Mixed content.** Vercel e HTTPS, deci backend-ul trebuie să fie HTTPS (Railway sau tunelul). Un URL `http://` e blocat de browser.
- **CORS.** Domeniul exact de Vercel trebuie în `CORS_ORIGINS`, fără slash la final.
- **Disk efemer pe Railway.** Ce se generează live dispare la redeploy. Tocmai de asta `cache/demo` e în git.
- **Nu redenumi câmpuri.** Dacă îți trebuie ceva nou, adaugă un câmp și anunță-l.

## Dacă ceva crapă

### Claude nu răspunde

Nu faci nimic: `captions.make` cade singur pe șabloane. Demo-ul merge.

### Randarea e prea lentă

2 stiluri în loc de 3, `-preset ultrafast`, 540x960. Ultima soluție: cache.

### Railway nu pornește

Tunel cloudflared de pe laptopul tău, laptopul la priză și fără sleep. Îi dai lui David noul URL.

### Totul cade pe scenă

`DEMO_MODE=cache`, sau David apasă „Folosește piesa demo”. Andrei are și videoul înregistrat.

Handoff Daniel · echipa Matrix · HACKSTAGE, 12–13 decembrie 2026 · rolurile și orarul vin din planul echipei.