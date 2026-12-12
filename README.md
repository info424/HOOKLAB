# HOOKLAB

Upload a song → 3 hooks → 9 vertical video variants → an explainable score and a winner to post first.
Team Matrix, HACKSTAGE 2026. Rules for working in this repo: `CLAUDE.md`. API contract: `CONTRACT.md`.

| Folder | What | Owner |
| --- | --- | --- |
| `api/` | FastAPI backend: hook detection, ffmpeg render, scoring, captions (Gemini/Claude), jobs, demo cache | Daniel |
| `web/` | Next.js frontend: upload, hooks on the waveform, variant grid, winner panel | David |

## Run everything locally (real backend, no mock)

```bash
./dev.sh            # API on :8000 + web on :3000, wired together
open http://localhost:3000
```

First time only:
- `cd api && python3.12 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt`
- `cp api/.env.example api/.env` and fill in `GEMINI_API_KEY` (without a key, captions use built-in templates)
- macOS: `ffmpeg` needs `drawtext` → `brew install ffmpeg-full && brew unlink ffmpeg && brew link --force ffmpeg-full`

Frontend only, on mock data: `cd web && cp .env.example .env.local && npm run dev` (mock is on by default there).

## Checks

- Backend tests: `cd api && .venv/bin/python -m pytest -q`
- End-to-end against any API: `api/scripts/smoke.sh http://localhost:8000 [song.mp3]`

Deploy (Railway + Vercel): see `api/DEPLOY.md`. Known open issues: `OPEN_POINTS.md`.
