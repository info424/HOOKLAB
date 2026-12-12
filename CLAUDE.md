# HOOKLAB — team rules for Claude

Team **Matrix** at HACKSTAGE (HALO Events, București), 24h build Dec 12 → demo Dec 13, 2026.
Three people use Claude in this repo. Read this file fully before touching code.

**Product:** upload a song → detect 3 hooks → render 3 vertical video variants per hook (9 total) →
score each with an explainable heuristic → show the winner and why. Pitch target: Jackpot challenge
"Automated content for artists". Judging: Impact 30, Functionality 25, Originality 20, Applicability 15,
Presentation 10.

Background docs in the repo root (read when you need context, don't rewrite them):
- `Matrix - Plan HACKSTAGE 24h (Copy).md` — team plan, schedule, checkpoints
- `HACKSTAGE idee câștigătoare.md` — the idea and the research behind it
- `HOOKLAB handoff Daniel.md` / `... David.md` / `... Andrei.md` — per-person guides with starter code

## Who owns what

| Person | Owns | Folder |
| --- | --- | --- |
| Daniel | Backend + AI pipeline (FastAPI, librosa, ffmpeg, Claude captions, cache) | `api/` |
| David | Frontend (Next.js, Tailwind, wavesurfer.js, Vercel) | `web/` |
| Andrei | Product, PM, pitch, demo script, demo song + b-roll (rights) | docs, slides, assets he hands over |

- **Read anything, edit only your owner's folder.** Before editing a file in someone else's folder,
  stop and ask the user. Say whose folder it is and what you'd change.
- **Andrei decides scope.** If something isn't in his 6-click demo script, don't build it.
- Find out who you're working for from `git config user.name` or the branch prefix. If unsure, ask.

## The API contract is law

`CONTRACT.md` is the single source of truth between `api/` and `web/`. `api/app/models.py` (Daniel)
and `web/lib/types.ts` (David) mirror it field for field.

- After hour 1 the contract is frozen. Changes are **additive only**: add fields, never rename,
  remove or change the type or meaning of a field.
- Any change to `CONTRACT.md` needs the user's explicit OK, and the user tells the team chat.
  Put the change in its own commit with a message starting `contract:`.
- JSON is UTF-8 `snake_case`. Times are float seconds with 2 decimals. Scores are integers 0–100.
- All media URLs are absolute, served by the backend under `/media/...`.
- Errors are always `{"error": {"code": "...", "message": "..."}}`. The only codes are
  `BAD_AUDIO`, `TOO_LARGE`, `NOT_FOUND`, `NOT_READY`, `PIPELINE_FAILED`.
- Hard invariants: `waveform` has exactly 400 values in [0,1]; exactly 3 hooks, sorted by score
  descending, `h1` best, each 8–15 s long; 9 variants (3 hooks × `lyric|punch|pov`); a variant's
  `score` equals the sum of its `score_breakdown` (hook ≤30, length ≤25, cut_density ≤25, caption ≤20).
- `track_id = "demo"` must always work from the cache, with no network, and `POST .../variants` for it
  may return a job already `done`.

## Hard rules (event rules, non-negotiable)

- **Art. 9.2:** never generate, clone or imitate the voice, face or likeness of a real person.
  Only the demo song Andrei brings (with the author's written consent) and b-roll filmed by the team.
  Caption prompts must tell the model not to mention or imitate real artists.
- **Code is written only during the event.** The handoff snippets are a starting guide, typed in today.
- **AI use must be declared.** Keep `AI_USAGE.md` (or a README section) listing which parts used AI.
- **No secrets in git.** `GEMINI_API_KEY` / `ANTHROPIC_API_KEY` live only in the local env/`.env` (gitignored) and in
  Railway variables. Never print keys in logs, commits or chat.
- **No real assets → wait.** Don't fabricate or download a substitute *demo* song or b-roll; the demo
  song and b-roll come only from Andrei. Exception for testing the pipeline: openly licensed songs
  (CC0 / CC-BY / Pixabay-style licenses, source and license recorded in `api/assets/dev/SOURCES.md`)
  may live in `api/assets/dev/`, which is gitignored. They are never committed, never frozen into
  `cache/demo`, never shown on stage or posted. Tests may generate synthetic audio/video in temp dirs.

## Language

- Code, comments, commit messages and these rules: **English**.
- Everything a user or the jury sees stays **Romanian**: hook `reason`/`label`, variant `reason`,
  `explanation`, captions, error `message`s, UI text. Keep diacritics (ă â î ș ț).

## Git workflow

- One repo, short branches: `daniel/<topic>`, `david/<topic>`, `andrei/<topic>`. Merge to `main`
  as soon as a step works. **`main` must always start.**
- If you're on `main` when starting a code change, create the owner's branch first.
- Before merging to `main`: pull `main`, run the owner's smoke tests, make sure the app starts.
- Never force-push. Never rewrite `main` history. Never commit `api/data/`, `.venv/`, `node_modules/`,
  `.env*` or `.claude/settings.local.json`.
- Commit often, small, with a clear message (`api: beat-aligned hook start`, `web: winner panel`).
- **Auto-push (Daniel's machine):** a local Stop hook (`.claude/hooks/auto-push.sh`, wired in
  `.claude/settings.local.json`) commits and pushes the current branch when Claude finishes a turn.
  It runs the API smoke tests first and only warns if they fail. Teammates can opt in by adding the
  same hook to their own `settings.local.json`.

## Backend (`api/`) — Daniel

Stack: Python **3.12**, FastAPI + Uvicorn + python-multipart, librosa/soundfile/numpy, ffmpeg CLI,
captions via **Gemini** (`GEMINI_API_KEY`, `GEMINI_MODEL`, default `gemini-3.5-flash-lite`, REST + JSON schema)
or Claude (`ANTHROPIC_API_KEY`, `claude-opus-5-5`); Gemini wins if both keys exist, `CAPTIONS_PROVIDER`
forces one; any failure falls back to Romanian templates. `api/.env` is loaded at startup (real env wins),
in-memory jobs with `ThreadPoolExecutor(3)`, JSON files on disk, Docker on Railway.

Layout (follow it):
```
api/
  Dockerfile  requirements.txt
  app/  main.py models.py store.py hooks.py variants.py scoring.py captions.py jobs.py freeze.py
  assets/broll/*.mp4    # team-filmed vertical clips (from Andrei)
  assets/fonts/Inter-Bold.ttf
  cache/demo/           # COMMITTED: track.json, results.json, audio.mp3, *.mp4, *.jpg
  data/                 # runtime output, gitignored
  tests/                # pytest smoke tests
```

Rules:
- **Follow the handoff code closely.** Change it only to fix a real bug or fill a gap
  (e.g. `models.py`, validation, job failure states), and say so to the user each time.
- **The demo must never depend on the network.** Claude caption calls fall back to templates on any
  error. `cache/demo` serves `track_id = "demo"` offline. `DEMO_MODE=cache` makes every upload
  return the demo track (stage safety net, only when Andrei says so).
- Every job must end in `done` or `failed`. Never leave the frontend polling forever.
- Always convert input to wav with ffmpeg before librosa.
- Burn captions with `drawtext=textfile=...`, never `text=` (diacritics, quotes, `:` break the filter).
  Font must have Romanian diacritics (Inter Bold). On macOS, Homebrew's plain `ffmpeg` has **no
  `drawtext`**: use `brew install ffmpeg-full && brew unlink ffmpeg && brew link --force ffmpeg-full`.
  Check with `ffmpeg -filters | grep drawtext`.
- Output video: 720×1280, H.264 + AAC, `+faststart`, audio starts at the hook. Thumbs 360×640 jpg.
- Performance target: 9 variants in **< 60 s**. If 60–120 s: drop to 2 styles or `-preset ultrafast`.
  Over 120 s: stage demo runs from cache (Andrei's call at checkpoint 1).
- **Media in git:** keep `cache/demo` small: encode at CRF 26–28 so the whole folder stays well under
  50 MB and no file nears GitHub's 100 MB limit. No Git LFS.
- CORS: exact origins from `CORS_ORIGINS` (comma-separated, no trailing slash) **plus**
  `allow_origin_regex` from `CORS_ORIGIN_REGEX`, default `^https://hooklab(-[a-z0-9-]+)?\.vercel\.app$`,
  so Vercel branch previews work too. Don't use a Next.js proxy: Vercel's ~4.5 MB body limit
  would break 20 MB uploads. Public base URL from `PUBLIC_BASE_URL`. The backend must be HTTPS in production (Railway; fallback `cloudflared`).
- Railway disk is ephemeral: anything that must survive a redeploy lives in git (`cache/demo`).

Commands (run from `api/`):
```
python3.12 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
python -m pytest -q                       # smoke tests: contract shapes, invariants
python -m app.freeze <track_id>           # freeze a finished run into cache/demo, then commit it
```

Smoke tests to keep green (`api/tests/`): `/api/health`; `GET /api/tracks/demo` shape (400 waveform
values, 3 sorted hooks, 8–15 s each); demo job is `done` with 9 variants; `results` sorted by score,
winner = first, every `score == sum(score_breakdown)`; error bodies match the error shape; caption
fallback works with no LLM key. Tests never call a real LLM (`tests/conftest.py` clears the keys).

## Frontend (`web/`) — David

Next.js (App Router, TypeScript) + Tailwind + wavesurfer.js v7 (Regions), `fetch` + `useState`,
poll the job every 1 s, deploy on Vercel with Root Directory = `web`.
- One screen, three states: upload → hooks on the waveform → variant grid + winner panel.
- `NEXT_PUBLIC_API_URL` and `NEXT_PUBLIC_USE_MOCK` are read at build time: redeploy after changing.
- Mock data in `lib/mock.ts` has exactly the contract's shape.
- Projector-readable: near-black background, white text, yellow only for what matters, nothing < 18 px.
- Load wavesurfer only inside `useEffect` with dynamic `import()` (no SSR). Start audio only from a click.
- "Folosește piesa demo" must reach results in < 5 s.

## Schedule checkpoints (hours from start)

| Hour | What |
| --- | --- |
| 0–1 | Demo script, contract frozen in `CONTRACT.md`, repo setup |
| 6–7 | **Checkpoint 1**: seconds for 9 variants → live or cache |
| 11 | Daniel hands David the HTTPS API URL |
| 12 | Public Vercel link green; **Checkpoint 2** at 12–13: full timed demo, ≤5 bugs each |
| 13–18 | Only bugs in the demo script, fallback cache, winner dashboard |
| 18 | **Feature freeze** |
| 18–24 | Rehearsals, backup video, sleep |

## How to work

- **Blocked on a human? Ask to pause, then continue.** When a step needs input from the user or a
  teammate (an asset, an account login, a key, a URL, a decision, a listening check), don't guess
  and don't silently skip it. Say exactly what's needed and from whom, and ask the user whether you
  can stop there. After they give the input, carry on from where you stopped.
  Subagents can't ask: they stop and report back what input they need, and the main session asks the user.

- Small steps that end in something runnable; verify before saying it works (run it, curl it, test it).
- When a step is done, give the user one line on what changed and what to tell teammates
  (especially anything that affects the contract, env vars or URLs).
- Don't add features, dependencies or abstractions the demo script doesn't need.
