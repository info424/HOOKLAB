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

## v2: from a predicted winner to a measured one

- **Edit a caption, get a new score.** Edit the text on any clip and press "Recalculează": the caption part
  (20 points) is scored on a 5-criterion rubric by Gemini or Claude, or by rules ("scor euristic") without a key.
- **Your own video.** Upload a video (mp4/mov, with a rights checkbox): 3 scored segments appear on a timeline
  above the audio waveform; drag one to re-score it.
- **Default model vs your data.** Upload a CSV of real results and every score is recomputed under the adapted
  model. Sample file: `web/public/sample/hooklab-sample.csv` (**made-up data**, labelled as such in the file and
  the UI). The CSV columns are listed in `CONTRACT.md`.
- **Feedback loop view.** "Cum învață" button or `L`: generate → post top 3 → check after a set time → learn →
  next batch. Solid boxes are in the app today, dashed boxes are the plan after the demo.

Scores are an explainable heuristic, never predicted views. Pitch notes and the scale-up path:
`docs/V2_CONCEPT.md`. AI use: `AI_USAGE.md`.

### Keyboard shortcuts (for the operator on stage)

| Key | Action |
| --- | --- |
| `D` | Use the demo song |
| `1` `2` `3` | Play hook 1, 2 or 3 |
| `G` | Generate the 9 clips |
| `N` | New track |
| `L` | Open or close the feedback-loop view |
| `Esc` | Stop audio and video; closes the feedback-loop view |

Shortcuts are ignored while typing in a text field.
