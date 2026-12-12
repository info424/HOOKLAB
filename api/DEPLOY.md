# HOOKLAB API: deploy runbook (Railway)

Goal: an HTTPS API URL for David **by hour 11**. All commands run from `api/`.

## Needs a human (can't be automated)

1. **Railway account + `railway login`** (opens a browser). Docker isn't needed locally: Railway builds the `Dockerfile`.
2. **`GEMINI_API_KEY`** (captions; or `ANTHROPIC_API_KEY`): paste it straight into `railway variables`. Never into git, chat or logs.
3. **David's exact Vercel production domain** (e.g. `https://hooklab.vercel.app`) for `CORS_ORIGINS`.
   Preview builds (`https://hooklab-<anything>.vercel.app`) already match the default `CORS_ORIGIN_REGEX`.
   If the Vercel project isn't named `hooklab`, set `CORS_ORIGIN_REGEX` too.
4. **Andrei's go-ahead** before you set `DEMO_MODE=cache` on stage.

## Before deploying

- `cache/demo` is frozen and committed (`python -m app.freeze <track_id>`, then commit). Without it
  `GET /api/tracks/demo` returns 404 on Railway. The image includes `cache/demo` and `assets/`. It leaves out
  `data/`, `.venv/`, `tests/`, `assets/dev/` and `.env*` (see `.dockerignore`).
- `python -m pytest -q` is green and `scripts/smoke.sh http://localhost:8000` passes locally.

## Deploy

```bash
npm i -g @railway/cli
railway login
railway init                 # new project "hooklab-api"
railway up                   # uploads api/ and builds the Dockerfile (python:3.12-slim + ffmpeg)
railway domain               # -> https://hooklab-api-xxxx.up.railway.app
railway variables \
  --set "GEMINI_API_KEY=..." --set "GEMINI_MODEL=gemini-3.5-flash-lite" \
  --set "PUBLIC_BASE_URL=https://hooklab-api-xxxx.up.railway.app" \
  --set "CORS_ORIGINS=https://hooklab.vercel.app,http://localhost:3000"
# optional: --set 'CORS_ORIGIN_REGEX=^https://hooklab(-[a-z0-9-]+)?\.vercel\.app$'
```

Setting variables triggers a redeploy. `PUBLIC_BASE_URL` has no trailing slash and must be the **https**
domain, or every `audio_url`/`video_url` points to the wrong host (mixed content in the browser).
`CORS_ORIGINS` is comma-separated, exact origins, no trailing slash. Railway sets `PORT`; the
container listens on `${PORT:-8000}`.

## Post-deploy checks

```bash
URL=https://hooklab-api-xxxx.up.railway.app
curl -s $URL/api/health                          # {"status":"ok"}
scripts/smoke.sh $URL                            # health, CORS, demo track/job/results, error shape
scripts/smoke.sh $URL path/to/song.mp3           # + live upload, job polling, results, video HEAD
```

`smoke.sh` prints `PASS`/`FAIL` lines and exits non-zero on any failure. `ORIGIN=https://<vercel-domain>`
overrides the CORS origin it tests. Use only the demo song from Andrei or a CC-licensed track from
`assets/dev/`.

**drawtext check** (captions are burned with `drawtext=textfile=`). Debian trixie's ffmpeg 7.1 should
have drawtext, because libavfilter10 depends on libfreetype6, but confirm once on the real image:

```bash
railway ssh -- sh -c 'ffmpeg -hide_banner -filters | grep drawtext'
```

`railway run` runs the command **on your laptop** with Railway's variables, so it does not test the
container. If `railway ssh` isn't available, a live upload through `smoke.sh` that reaches `done` with
captions on the video proves it too. A `No such filter: 'drawtext'` in `railway logs` means it's missing.

Keep `railway logs` open during the demo rehearsals.

## Send David

One line in the team chat: **`NEXT_PUBLIC_API_URL=https://hooklab-api-xxxx.up.railway.app`** (https, no
trailing slash). He must **redeploy on Vercel** after setting it, because the value is read at build time.

## Resilience

- **Ephemeral disk.** Anything generated live (`data/t_*`) disappears on every redeploy or restart.
  Only `cache/demo` (in git, copied into `data/demo` at startup) survives. Don't redeploy between a
  live upload and showing its results.
- **`DEMO_MODE=cache` safety net.** `railway variables --set DEMO_MODE=cache` makes every upload return
  the demo track. Use it only on Andrei's call. Turn it off with `railway variables --set DEMO_MODE=off` (only the exact value `cache` is
  checked) or delete it in the dashboard's Variables tab.
  Each change redeploys, which takes about a minute, so decide before going on stage.
- **Claude down?** Captions fall back to templates by themselves. Nothing to do.
- **Rendering too slow?** Use 2 styles, `-preset ultrafast`, 540x960. Last resort: the cache.
- **Everything fails on stage?** Use `DEMO_MODE=cache`, or David clicks "Folosește piesa demo". Andrei has the backup video.

## Plan B: cloudflared tunnel (if Railway isn't up within 30 minutes)

```bash
brew install cloudflared                          # once
export PUBLIC_BASE_URL=https://<random>.trycloudflare.com   # set after the tunnel prints its URL
export CORS_ORIGINS=https://hooklab.vercel.app,http://localhost:3000
uvicorn app.main:app --host 0.0.0.0 --port 8000   # restart after setting PUBLIC_BASE_URL
cloudflared tunnel --url http://localhost:8000    # prints https://<random>.trycloudflare.com
scripts/smoke.sh https://<random>.trycloudflare.com
```

Keep the laptop plugged in with sleep disabled (`caffeinate -dims`), and use the local ffmpeg with
drawtext (`ffmpeg-full`, see CLAUDE.md). The tunnel URL changes on every `cloudflared` restart, so send
David the new URL each time. He has to redeploy Vercel.
