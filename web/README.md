# HOOKLAB — frontend (`web/`)

One screen, three states: upload a track → see the 3 hooks on the waveform and play them → see the 9 scored video variants and the winner, explained. Next.js (App Router, TypeScript) + Tailwind + wavesurfer.js. Owner: David. The API contract lives in `../CONTRACT.md`; `lib/types.ts` mirrors it field for field.

## Run

```
npm install
cp .env.example .env.local
npm run dev            # http://localhost:3000
npm run build          # same build Vercel runs
```

## Environment

| Variable | Meaning |
| --- | --- |
| `NEXT_PUBLIC_API_URL` | Backend base URL. Local `http://localhost:8000`, production = Daniel's HTTPS Railway URL. |
| `NEXT_PUBLIC_USE_MOCK` | `1` = fixed mock data from `lib/mock.ts`, `0` = real API. |

Both are baked in at **build time**. After changing them on Vercel, redeploy.

## Deploy (Vercel)

Git integration on the repo, **Root Directory = `web`**. `main` → production, other branches → preview URLs (allowed by the backend's CORS regex).

## Stage shortcuts

| Key | Action |
| --- | --- |
| `D` | Use the demo track (upload screen) |
| `1` / `2` / `3` | Play / stop hook 1, 2, 3 |
| `G` | Generate the 9 variants |
| `N` | New track (back to upload) |
| `Esc` | Stop all audio and video |
| `A` | Hidden AI test panel for the team: checks the Gemini connection with one live scoring call (no header button) |

## Any screen size

The root font size is fluid (`clamp(16px, 0.55vw + 11px, 24px)` in `app/globals.css`). Every rem-based size scales with the screen, from phone to projector to 4K, and the variant grid auto-fills columns.

## Mock media

The files in `public/mock/` (`audio.mp3`, `1.mp4`–`3.mp4`, `1.jpg`–`3.jpg`) are **synthetic placeholders**, generated with ffmpeg (tones and colored boxes). They are **not** the demo song or b-roll. Replace them with Andrei's assets under the same filenames.
