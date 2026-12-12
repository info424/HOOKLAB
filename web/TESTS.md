# HOOKLAB website tests

Every automated test that covers the website (`web/`) and the API it calls: how to run them, what the
last run found, and what is still not covered.

**141 cases: 127 pass, 9 fail, 5 blocked.** Two runs make up that total:

- **Static and mock data** (62 cases, including the 14 new animation cases): 12 Dec 2026 on commit
  `8cf61ff` (`frontend`) plus the animation work that was not committed yet (`lib/motion.ts`, `fx-*`
  classes). 58 pass, 4 fail. The same 4 failed before the animation work.
- **Real backend and API** (79 cases): **not rerun this time.** Results are from the last full run, on
  commit `cbe57e6` (`main`): 69 pass, 5 fail, 5 blocked.

Backend unit tests (`api/tests`): 87 tests, 81 pass, 5 fail, 1 skipped (last full run).

> The browser test runner is not in the repo yet. It lives in a temporary folder on David's Mac,
> `/private/tmp/claude-501/s/883840674172/scratchpad/tests/`, which a reboot can delete. See [Gaps](#gaps).

## At a glance

| Layer | What it does | Cases | Last run |
| --- | --- | --- | --- |
| Static | Type check, lint, and two production builds (mock data and real API) | 4 | 4 pass |
| Browser, mock data | Drives a production build with `NEXT_PUBLIC_USE_MOCK=1` in headless Chrome | 44 | 40 pass, 4 fail |
| Animations, mock data | Records every frame of the demo's screen changes: which properties animate, how long, frame gaps, layout shifts, input during animations, reduced motion | 14 | 14 pass |
| Browser, real backend | Drives a production build against a local backend; some responses are faked in the browser to force errors | 62 | 56 pass, 5 fail, 1 blocked (not rerun with the animations) |
| API end-to-end | HTTP checks on the endpoints the site calls, the media files, CORS and upload limits | 17 | 13 pass, 4 blocked (not rerun with the animations) |
| Backend unit and integration (Daniel) | `pytest` in `api/tests`, no network, no LLM keys | 87 | 81 pass, 5 fail, 1 skipped |

There are no unit tests inside `web/`, so almost all frontend coverage comes from the browser cases.
For a 24-hour build whose product is a six-click demo, that trade is fine, as long as the browser suite
keeps running.

## Open failures

From the last run. The 9 failing cases come down to 6 problems; 5 cases are blocked by one missing tool.

| Cases | What happens | Likely cause | Next step |
| --- | --- | --- | --- |
| KB-09 | D, G and N do nothing when Caps Lock or Shift is on | Keys are compared in lowercase only ([app/page.tsx:129](app/page.tsx#L129)) | David: fix. Stage risk |
| VG-06, VG-08 | Hook audio and a clip play at the same time | A clip pauses only other videos ([components/VariantCard.tsx:15](components/VariantCard.tsx#L15)); a hook doesn't pause videos ([components/HookWaveform.tsx:59](components/HookWaveform.tsx#L59)) | David: fix |
| WV-08 | Uncaught `NotSupportedError` when a hook is clicked and the audio file is missing | `r.play(true)` has no `.catch` ([components/HookWaveform.tsx:65](components/HookWaveform.tsx#L65)) | David: fix |
| TX-PH, TX-KBD | 28 texts are 16 px on a phone; shortcut hints are 15.2 px on a laptop | The root size bottoms out at 16 px ([app/globals.css:16](app/globals.css#L16)); `kbd` is `0.75em` ([app/globals.css:33](app/globals.css#L33)) | David: fix |
| PF-01 | With mock data, demo to winner takes 5.6 s (limit 5 s), unchanged by the animations. The real backend takes 0.4 s | The mock job reveals 2 variants per 1 s poll ([lib/mock.ts](lib/mock.ts)) | David: fix if Vercel runs on mock data |
| DL-04, DL-05 | No QR code in the winner panel | Not built: the QR waits for Andrei's approval | Andrei decides |
| API-00, API-13, API-14, API-16, E2E-02 (blocked) | Rendering fails on David's Mac | Homebrew's plain `ffmpeg` has no `drawtext` filter | `brew install ffmpeg-full`, then run again |

## How to run

### Quick checks

From `web/`, about a minute:

```bash
npx tsc --noEmit && npm run lint && npm run build
```

### Full suite

About 7 minutes for everything:

```bash
R=/private/tmp/claude-501/s/883840674172/scratchpad/tests
bash $R/run.sh                     # all areas
bash $R/run.sh static mock         # no backend needed
bash $R/run.sh api real            # API checks and real-backend UI cases
ONLY=KB,UP-0 bash $R/run.sh mock   # only UI cases whose id starts with KB or UP-0
ONLY=ANIM bash $R/run.sh mock      # only the animation cases (about 2 minutes)
OUT=/some/dir node $R/anim_record.mjs http://localhost:<port> 3   # frames, clips and timings of the 5 screen changes
```

You need:

- Node 26 and Google Chrome in `/Applications`.
- `api/.venv` with Python 3.12. From `api/`:
  `python3.12 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt`.
- For the rendering cases, an `ffmpeg` with the `drawtext` filter: `brew install ffmpeg-full`. The runner
  finds `/opt/homebrew/opt/ffmpeg-full/bin` by itself; for another location, set `FFMPEG_DIR`.

The runner copies `web/` and `api/`, builds the copies, starts its own servers on free ports and drives
headless Chrome through the DevTools protocol (Node's built-in WebSocket, no Playwright). LLM keys are
unset, so captions come from the Romanian templates. It never writes to the repo and stops only the
processes it started.

Results land in `$R/out/`:

- `summary.txt`: one line per case (PASS, FAIL, WARN, BLOCK, SKIP), then the totals. WARN means the case
  ran but headless Chrome could not measure it reliably (only the frame-timing case can give it); check by eye.
- `screenshots/`: each screen at three sizes, plus `FAIL-<id>.png` for each failure.
- `logs/`: builds, servers, pytest and the smoke script; `small-text.json` lists every text under 18 px;
  `anim-recording.json` holds every animation, frame gap and layout shift the animation cases recorded.

Many cases match exact Romanian UI strings. When you change UI text, update the matching case in the runner.

### Backend only

```bash
cd api
.venv/bin/python -m pytest -q                          # 87 tests
bash scripts/smoke.sh http://localhost:8000            # against a running backend
bash scripts/smoke.sh http://localhost:8000 song.mp3   # also uploads and renders a song
ORIGIN=https://<vercel-domain> bash scripts/smoke.sh https://<railway-url>   # the deployed API
```

## Coverage targets

| Target | Goal | Now |
| --- | --- | --- |
| Demo script | Each of the 6 clicks covered with mock data and with the real backend | Covered, see the map below |
| Failure states | A UI case for every contract error code, a lost job and a dead server | Covered, see below |
| Layout | Upload, hooks and results at 1920×1080, 1280×800 and 390×844: no sideways scroll, nothing cut off | Pass |
| Text size | Nothing under 18 px on any screen, shortcut hints included | Fails on phones and for hints |
| Demo speed | "Folosește piesa demo" to winner in under 5 s | Real backend 0.4 s; mock data 5.6 s |
| No internet | The demo calls only the backend | Pass |
| Animations | Only transform, opacity or clip-path animate; no animation over 1 s; input works during every animation; reduced motion shows every state at once; demo to settled winner no slower than before (6.2 s budget) | Pass (14 of 14), mock data only |
| Release gate | 0 FAIL before Check 2, except the QR while it waits for Andrei | 7 cases to fix |

### The six demo clicks

From the table in `HOOKLAB handoff David.md`. If Andrei's script has changed, his version wins.

| Click | The jury must see | Cases |
| --- | --- | --- |
| 1. Use the demo track | "Caut hook-urile…", then the waveform | UP-06, UP-07, UP-08, WV-01, WV-02, WV-03, PF-01, PF-02 |
| 2. Click Hook 1 | The song starts at the chorus; its region is highlighted | WV-04, WV-05, WV-06, WV-07, KB-01, KB-06 |
| 3. "Generează 9 variante" | The progress bar; clips appear one by one | KB-03, JP-01, JP-02, VG-01 |
| 4. Click a clip | The vertical clip plays with sound, from the hook | VG-04, VG-05, VG-06, VG-07, VG-08, KB-07 |
| 5. Winner on top | Big score, bars, explanation, the 3 numbers | WP-01, WP-02, WP-03, WP-04, VG-02, VG-03 |
| 6. Download or copy | Ready to post today | DL-01, DL-02, DL-03, DL-06, DL-07 |
| Whole run | No errors from start to finish | E2E-01, GEN-01, PF-03 |

### Failure states

| What goes wrong | Cases |
| --- | --- |
| `BAD_AUDIO`: not audio, or too short | UP-11, UP-12, API-08 |
| `TOO_LARGE`: over 20 MB (exactly 20 MiB is accepted) | UP-10, UP-14, API-09 (accepted: UP-15, API-10) |
| `NOT_FOUND`: job lost after a server restart, unknown ids | JP-08, API-07 |
| `NOT_READY`: results asked for too early | JP-06, JP-12, JP-13, ERR-07, API-12 |
| Generation fails (job `failed`) | FJ-01, FJ-02, FJ-03, FJ-04, FJ-05, FJ-06 |
| Server down or network failure | ERR-01, ERR-05, ERR-08, JP-07, JP-10, JP-11 |
| Odd answers: 500 with a message, a 502 page, HTML instead of JSON, 409 on generate | ERR-03, ERR-04, ERR-09, ERR-06 |

## All cases

**Mode:** `build` is a static check; `mock` uses a production build with mock data; `real` uses a
production build against a local backend. "Injected" means the browser fakes that response through
DevTools request interception, to test a failure on demand. **Result** is from the last run. Missing ids
(UP-09, KB-04, ERR-02) are intentional.

### Static checks (4)

| ID | Mode | Steps | Expected | Result |
| --- | --- | --- | --- | --- |
| ST-01 | build | `next typegen`, then `tsc --noEmit` on a copy of `web/` | No type errors | PASS |
| ST-02 | build | `eslint --max-warnings=0 app components lib` | No errors or warnings | PASS |
| ST-03 | mock | Production build with `NEXT_PUBLIC_USE_MOCK=1` | Build succeeds | PASS |
| ST-04 | real | Production build with `NEXT_PUBLIC_USE_MOCK=0` and the local API URL | Build succeeds | PASS |

### Upload screen (14)

| ID | Mode | Steps | Expected | Result |
| --- | --- | --- | --- | --- |
| UP-01 | mock | Open the app | Headline, drop zone, "MP3 sau WAV, maxim 20 MB", demo button | PASS |
| UP-02 | mock | Read the file input's `accept` | Contains .mp3 and .wav | PASS |
| UP-03 | mock | Choose an mp3 in the file picker | Hooks screen with 3 hooks | PASS |
| UP-04 | mock | Drag and drop a .wav onto the drop zone | Hooks screen | PASS |
| UP-05 | mock | Click the notes field, type `d g n 1` | The text is typed; no shortcut fires | PASS |
| UP-06 | mock | Upload, look within 1.2 s | "Caut hook-urile…" spinner; demo button disabled | PASS |
| UP-07 | mock | Click "Folosește piesa demo" | Hooks screen | PASS |
| UP-08 | mock | Press D | Hooks screen | PASS |
| UP-10 | real | Upload a WAV of 20 MiB + 2 bytes | Alert "Fișierul are peste 20 MB."; stays on upload; nothing sent | PASS |
| UP-11 | real | Upload a text file named .mp3 | Alert "Nu pot citi fișierul audio." | PASS |
| UP-12 | real | Upload 5 s of audio | Alert: at least 20 seconds needed | PASS |
| UP-13 | real | After a failed upload, pick a good file | Upload works, hooks shown | PASS |
| UP-14 | mock | Pick a file over 20 MB, then a good one | Rejected in the browser with the Romanian message; the next upload works | PASS |
| UP-15 | real | Upload exactly 20 MiB in the browser | Accepted, hooks shown | PASS |

### Waveform and hooks (8)

| ID | Mode | Steps | Expected | Result |
| --- | --- | --- | --- | --- |
| WV-01 | mock | Demo, read the header | Title, BPM, duration 3:04 | PASS |
| WV-02 | mock | Inspect the waveform | Canvas drawn; 3 regions at start_sec/duration (within 1%) | PASS |
| WV-03 | mock | Read the 3 hook cards | Sorted 91/78/64 with label, start time, reason | PASS |
| WV-04 | mock | Click hook 1 | Audio starts at 62.4 s; the card shows Stop | PASS |
| WV-05 | mock | Click the active hook again | Audio stops | PASS |
| WV-06 | mock | Play hook 1, then click hook 2 | Plays from 118 s; only one card active | PASS |
| WV-07 | real | Demo from the cache; click hook 1 | Cards match the API's scores and labels; audio starts at h1.start_sec | PASS |
| WV-08 | real | audio.mp3 returns 404 | No crash; hook cards and Generate still usable | **FAIL**: uncaught `NotSupportedError` on hook click |

### Keyboard shortcuts: D, 1/2/3, G, N, Esc (10)

| ID | Mode | Steps | Expected | Result |
| --- | --- | --- | --- | --- |
| KB-01 | mock | Press 1, 2, 3, then 3 again | Each hook plays from its start; the second press stops | PASS |
| KB-02 | mock | Press 1 2 3 G N on the upload screen | Nothing happens | PASS |
| KB-03 | mock | Press G on the hooks screen | Generation runs to results | PASS |
| KB-05 | mock | Press N on hooks and on results | Back to upload | PASS |
| KB-06 | mock | Play hook 1, press Esc | Audio stops | PASS |
| KB-07 | mock | Play a clip, press Esc | Video pauses | PASS |
| KB-08 | mock | Ctrl+D, Cmd+D, Alt+D | Ignored | PASS |
| KB-09 | mock | Press D, G, N as capitals (Caps Lock on stage) | Same as lowercase | **FAIL**: capital D does nothing |
| KB-10 | mock | Click the HOOKLAB logo | Back to upload | PASS |
| KB-11 | mock | Press D on the hooks screen | Ignored | PASS |

### Job progress (13)

| ID | Mode | Steps | Expected | Result |
| --- | --- | --- | --- | --- |
| JP-01 | mock | Generate, sample the counter and the bar | "X din 9" rises; the bar grows | PASS |
| JP-02 | mock | Mid-job, count cards and placeholders | They add up to 9 | PASS |
| JP-03 | mock | Press N mid-job, wait 7 s, generate again | The old job never comes back; the second run works | PASS |
| JP-04 | real | Running job (injected), count polls, press N | About 1 poll per second; polling stops after N | PASS |
| JP-05 | real | After results, wait | No more job polls | PASS |
| JP-06 | real | Results answer 409 twice, then 200 | Winner shown, no error | PASS |
| JP-07 | real | 3 job polls fail at network level, then the job fails | Polling survives the blip | PASS |
| JP-08 | real | Job poll returns 404 (server restarted) | "Serverul a pierdut generarea…", retry and demo buttons; polling stops | PASS |
| JP-09 | real | Press N while POST variants is in flight | Stays on upload, no stale error | PASS |
| JP-10 | real | Every job poll fails at network level | Keeps trying for about 30 polls, then error with retry and demo; polling stops | PASS |
| JP-11 | real | One job poll hangs for 25 s | Aborted after 10 s; polling continues | PASS |
| JP-12 | real | Demo job done, results 409 until restored; click "Reîncarcă rezultatele" | Error and reload button; reload shows the winner | PASS |
| JP-13 | real | Same, after a polled job reaches done | Same | PASS |

### Variant grid (8)

| ID | Mode | Steps | Expected | Result |
| --- | --- | --- | --- | --- |
| VG-01 | mock | Generate from the demo | 9 cards | PASS |
| VG-02 | mock | Read the card scores | Sorted from high to low | PASS |
| VG-03 | mock | Look for the badge | Exactly one "CÂȘTIGĂTOARE", on the first card | PASS |
| VG-04 | mock | Click a clip, click it again | Plays from 0 with sound, then pauses | PASS |
| VG-05 | mock | Play clip 2, then clip 3 | Only one video playing | PASS |
| VG-06 | mock | Play hook audio, then a clip | Only one sound at a time | **FAIL**: both play |
| VG-07 | real | Load all clips of the demo | 9 videos at 720×1280; all posters load | PASS |
| VG-08 | mock | Play a clip, then press 1 (hook audio) | Only one sound at a time | **FAIL**: both play |

### Winner panel (4)

| ID | Mode | Steps | Expected | Result |
| --- | --- | --- | --- | --- |
| WP-01 | mock | Wait for results | The page scrolls the winner into view | PASS |
| WP-02 | mock | Read the score and breakdown | 4 rows that add up to the winner's score | PASS |
| WP-03 | mock | Read the explanation and stats | Explanation, variant count, seconds, hours saved | PASS |
| WP-04 | mock | Play the winner video | It plays | PASS |

### Downloads and QR (7)

| ID | Mode | Steps | Expected | Result |
| --- | --- | --- | --- | --- |
| DL-01 | mock | Click "Descarcă varianta" | `hooklab-<id>.mp4` saved and readable | PASS |
| DL-02 | real | Same, with the backend on another origin | File saved (H.264 + AAC), no fallback | PASS |
| DL-03 | mock | Click "Copiază textul postării" | "Copiat ✓"; clipboard has the post text and #hashtags | PASS |
| DL-04 | real | Look for a QR code in the winner panel | Square QR, at least 120 px | **FAIL**: not built, waits for Andrei |
| DL-05 | real | Decode the QR (BarcodeDetector) | Absolute URL of the winning clip | **FAIL**: no QR |
| DL-06 | real | The video fetch fails on download | "Descărcarea nu a mers" and a "Deschide clipul" link (new tab); button enabled again | PASS |
| DL-07 | real | Restore the network, download again | File saved; the fallback link disappears | PASS |

### Failed job recovery (6)

| ID | Mode | Steps | Expected | Result |
| --- | --- | --- | --- | --- |
| FJ-01 | real | Job ends failed (injected, with a raw ffmpeg error) | Romanian alert, no raw detail, "Încearcă din nou" and demo buttons, no pulsing placeholders | PASS |
| FJ-02 | real | Press G, then the retry button | A new job starts; the old alert clears | PASS |
| FJ-03 | real | Press D after the failure, generate | The demo loads and reaches results | PASS |
| FJ-04 | real | Press N after the failure | Upload screen; alert cleared | PASS |
| FJ-05 | real | POST variants answers with a job that already failed | Alert at once | PASS |
| FJ-06 | real | Real failure (ffmpeg without `drawtext`): upload, generate, then D | Romanian alert, buttons, demo recovers. Skipped once `drawtext` exists | PASS |

### API errors and backend offline (8)

| ID | Mode | Steps | Expected | Result |
| --- | --- | --- | --- | --- |
| ERR-01 | real | Refuse every API call; click demo; restore; press D | "Nu pot contacta serverul…", then recovery | PASS |
| ERR-03 | real | GET demo returns a 500 contract error | The backend's message is shown | PASS |
| ERR-04 | real | GET demo returns a 502 HTML page | "Eroare 502" | PASS |
| ERR-05 | real | The network fails during upload | Error shown; upload not stuck busy | PASS |
| ERR-06 | real | POST variants returns 409 | Message shown; stays on hooks; button enabled | PASS |
| ERR-07 | real | Results always 409, then press N | Message after the retries; N works | PASS |
| ERR-08 | real | Kill the backend mid-session (runs last) | "Nu pot contacta serverul…" on G and D | PASS |
| ERR-09 | real | GET demo answers 200 with HTML | "Răspuns invalid de la server." | PASS |

### Demo speed and full flow (6)

| ID | Mode | Steps | Expected | Result |
| --- | --- | --- | --- | --- |
| PF-01 | mock | Click demo, generate, time to the winner | Under 5 s | **FAIL**: 5.6 s |
| PF-02 | real | Same against the real backend, including video metadata | Under 5 s | PASS (0.4 s) |
| PF-03 | real | Record every request during the demo | Only localhost, so it works with no internet | PASS |
| E2E-01 | real | Demo: hooks, play, generate, play a clip, Esc | Winner matches the API; no console errors | PASS |
| E2E-02 | real | Upload synthetic audio in the browser, generate | 3 hooks, 9 variants, a winner | BLOCK: upload and hooks work; rendering needs `drawtext` |
| GEN-01 | mock | Full flow, then reset | No uncaught exceptions or console errors | PASS |

### Screen sizes (11)

Projector (PJ) 1920×1080, laptop (LT) 1280×800, phone (PH) 390×844.

| ID | Mode | Steps | Expected | Result |
| --- | --- | --- | --- | --- |
| SC-PJ-UPLOAD | real | Upload screen at 1920×1080; screenshot | No sideways scroll; no controls cut off | PASS |
| SC-PJ-HOOKS | real | Hooks screen at 1920×1080; screenshot | Same | PASS |
| SC-PJ-RESULTS | real | Results screen at 1920×1080; screenshot | Same | PASS |
| SC-LT-UPLOAD | real | Upload screen at 1280×800; screenshot | Same | PASS |
| SC-LT-HOOKS | real | Hooks screen at 1280×800; screenshot | Same | PASS |
| SC-LT-RESULTS | real | Results screen at 1280×800; screenshot | Same | PASS |
| SC-PH-UPLOAD | real | Upload screen at 390×844; screenshot | Same | PASS |
| SC-PH-HOOKS | real | Hooks screen at 390×844; screenshot | Same | PASS |
| SC-PH-RESULTS | real | Results screen at 390×844; screenshot | Same | PASS |
| SC-PJ-FOLD | real | Hooks screen at 1920×1080 | Generate button visible without scrolling | PASS |
| SC-LT-FOLD | real | Hooks screen at 1280×800 | Generate button visible without scrolling | PASS |

### No text under 18 px (4)

| ID | Mode | Steps | Expected | Result |
| --- | --- | --- | --- | --- |
| TX-PJ | real | Computed size of every visible text on the 3 screens at 1920×1080, waveform labels included | All at least 18 px (hints are checked in TX-KBD) | PASS |
| TX-LT | real | Same at 1280×800 | All at least 18 px | PASS |
| TX-PH | real | Same at 390×844 | All at least 18 px | **FAIL**: 28 texts at 16 px, e.g. the "Hook 1–3" waveform labels |
| TX-KBD | real | Shortcut hints (`<kbd>`) on projector and laptop | All at least 18 px | **FAIL**: 9 hints, the smallest 15.2 px |

### Romanian text and diacritics (5)

| ID | Mode | Steps | Expected | Result |
| --- | --- | --- | --- | --- |
| RO-01 | mock | Check the document language and title | `lang=ro`, title HOOKLAB | PASS |
| RO-02 | real | Results screen strings | Exact strings with ă â î ș ț | PASS |
| RO-03 | real | Scan the upload and results text | No cedilla ş/ţ, no English, no missing diacritics | PASS |
| RO-04 | real | Scan the API's texts (reasons, explanation, captions, errors) | Romanian with diacritics | PASS |
| RO-05 | real | Fonts loaded for body and headings vs ăâîșțĂÂÎȘȚ | Every letter covered by a loaded font | PASS |

### API end-to-end: the demo track and a synthetic upload (17)

| ID | Mode | Steps | Expected | Result |
| --- | --- | --- | --- | --- |
| API-00 | real | `pytest -q` on a copy of `api/`, no LLM keys | All pass | BLOCK: 5 render tests need `drawtext` (81 pass, 1 skipped) |
| API-01 | real | GET /api/health | `{"status":"ok"}` | PASS |
| API-02 | real | GET /api/tracks/demo and its audio | 400 waveform values, 3 sorted hooks of 8–15 s, audio 200 | PASS |
| API-03 | real | Demo variants, job, results | Job already done, 9 variants, invariants hold, under 5 s | PASS |
| API-04 | real | ffprobe all 9 demo videos and thumbnails | 720×1280 H.264 + AAC, durations match, thumbnails 360×640 | PASS |
| API-05 | real | Size of `cache/demo` | Under 50 MB | PASS |
| API-06 | real | CORS on the API, `/media`, preflight, a foreign origin | The site's origin allowed, others not | PASS |
| API-07 | real | Unknown ids, bad body, missing file | Contract error shape and codes | PASS |
| API-08 | real | Upload an empty file, a non-audio file, 5 s of audio | 400 BAD_AUDIO with Romanian messages | PASS |
| API-09 | real | Upload 20 MiB + 2 bytes | 413 TOO_LARGE | PASS |
| API-10 | real | Upload exactly 20 MiB | 200 Track | PASS |
| API-11 | real | Upload a synthetic 45 s song | 200 Track, invariants hold, under 20 s | PASS |
| API-12 | real | Results before any job | 409 NOT_READY | PASS |
| API-13 | real | Generate and poll every second | Done 9/9, progress only goes up, under 60 s | BLOCK: no `drawtext` |
| API-14 | real | Results and media of that job; grab a caption frame | Invariants hold, files valid | BLOCK: needs API-13 |
| API-15 | real | Upload with `DEMO_MODE=cache` | Returns the demo track | PASS |
| API-16 | real | `api/scripts/smoke.sh` against the test backend | 0 failures | BLOCK: live render needs `drawtext` (17 pass, 1 fail) |

### API URL clean-up (2)

| ID | Mode | Steps | Expected | Result |
| --- | --- | --- | --- | --- |
| URL-01 | real | Build with `NEXT_PUBLIC_API_URL` ending in `///`; full demo | Every request is `<base>/api/...` | PASS |
| URL-02 | real | Build with `NEXT_PUBLIC_API_URL` empty; click demo | Requests go to `http://localhost:8000/api/tracks/demo` | PASS |

### Animations (14)

`ui_anim.mjs` records every frame in headless Chrome at 1280×800: each animation from
`document.getAnimations()` (the properties in its keyframes, duration, delay, target), inline styles that
JavaScript changes frame after frame, count-ups, layout shifts, input events, scroll and
`requestAnimationFrame` gaps. It covers the five screen changes of the demo: **load** (open the app),
**demo** (click "Folosește piesa demo"), **hook** (click Hook 1), **gen** (Generate, progress, cards,
results, winner reveal and scroll) and **reset** (press N). "Settled" means the final screen is there,
no animation is running and nothing has moved for 400 ms (600 ms after Generate).

| ID | Mode | Steps | Expected | Result |
| --- | --- | --- | --- | --- |
| ANIM-01 | mock | Reduced motion (`prefers-reduced-motion: reduce`), the five screen changes | Each screen in its final form at once: nothing animates over 50 ms (color-only up to 200 ms), no animated scroll; only the upload spinner and the placeholders keep moving | PASS (failed before: the progress bar's `width` and the winner's smooth scroll still moved) |
| ANIM-02 | mock | The five screen changes, recorded twice | Only transform, translate, scale, rotate, opacity or clip-path animate; color transitions are listed, not failed; any layout property fails | PASS: transform, opacity, clip-path; colors on the hook cards (failed before: the progress bar animated `width`) |
| ANIM-03 | mock | On each settled screen and mid-job: endless animations; the page's own animation-frame calls | None on a settled screen; mid-job only the placeholders; no animation loop when idle | PASS |
| ANIM-04 | mock | Duration and delay of every animation; time to settle | No animation or delay over 1 s, delay plus duration at most 1.5 s; each screen settles within 1.5 s of changing | PASS: longest 600 ms, longest delay 470 ms |
| ANIM-05 | mock | Press 1 100 ms after the hook cards appear, while they are still animating in | Hook 1 plays from 62.4 s; card 1 shows Stop | PASS: sound after 10 ms |
| ANIM-06 | mock | Press G 100 ms after the hook cards appear | Progress within 1.5 s, then results | PASS: progress after 6 ms |
| ANIM-07 | mock | Press N 100 ms after the winner appears (reveal running); click demo while the upload screen animates in | Upload screen within 1 s; demo button not covered and works; old results never come back | PASS: upload after 14 ms |
| ANIM-08 | mock | Frame gaps during each screen change, two runs | No gap over 100 ms and fewer than 3 over 50 ms while something animates | PASS: no frame over 16.8 ms |
| ANIM-09 | mock | Layout shifts per screen change | Reported for each; fails only for a shift right after the user's input (over 0.01, or spread over 3+ frames) | PASS. After input at most 0.0022. Results landing: 0.249 (0.537 before) |
| ANIM-10 | mock | Generate, wait until settled, read the winner; scroll to the bottom | Score 88; bars filled 27/30, 22/25, 22/25, 17/20 of their track (within 2%); cards in score order with the badge on the first; nothing left faded or out of place | PASS |
| ANIM-11 | mock | Click demo, then Generate as soon as it shows; time to the settled winner | At most 6.2 s (5.9 s before the animations) | PASS: 6.01 s |
| ANIM-12 | mock | Click Generate and watch the ~150 ms exit of the reasons and the button | During it the "Pornesc…" button is `inert` and `aria-hidden`, the reasons are `aria-hidden`; focus leaves the inert button within 1 frame; Hook 1 still clickable; afterwards the button is gone and the variants are fully visible | PASS: 152 ms |
| ANIM-13 | mock | The same with reduced motion | No exit; the variants show within 100 ms | PASS: 13 ms |
| ANIM-14 | mock | At 1920×1080, as results land, press on a card that is still gliding to its new place (at 1280×800 and on phones no card is on screen during the glide) | The card under the pointer plays, with sound | PASS |

**Before and after the animation work.** Median of 3 runs on production builds with mock data, 1280×800.
"Before" is the committed UI at `f2c7e3f`. Frames, short clips and contact sheets of both runs are in
`/private/tmp/claude-501/s/883840674172/scratchpad/anim/before/` and `.../anim/after/`.

| Screen change | Input to settled, before → after | What moves now | Layout shift after input | Layout shift without input |
| --- | --- | --- | --- | --- |
| Load | 385 → 254 ms | The upload panel rises 0.4rem and fades in over 220 ms (was 350 ms) | – | 0 → 0 |
| Demo → hooks | 764 → 1084 ms (screen ready at 440 ms both) | Title and reasons fade, the waveform wipes in left to right (600 ms), the hook cards drop in one after another, then the Generate button fades in. Every button works from the first frame | 0.0022 → 0.0022 | 0 → 0 |
| Hook 1 | 162 → 329 ms | The card gives a short press (320 ms) and the other waveform regions dim | 0 → 0.0002 | 0 → 0 |
| Generate → winner | 5396 → 5498 ms (winner on screen at 5.02 s both) | A 150 ms exit of the reasons and button; the progress bar reveals with clip-path (was a `width` transition); each card takes its own placeholder's place; on results the cards glide into score order; the winner's clip rises out of its card, the score lands, the bars fill and the numbers rise | 0 → 0.0001 | 0.537 → 0.249 |
| N → upload | 359 → 221 ms | Same as Load | 0.0022 → 0.0022 | 0 → 0 |

No frame took longer than 16.8 ms in either version. Demo to winner (PF-01, screen ready) stays at 5.6 s.

## Backend tests (`api/`, Daniel)

`pytest`, 87 tests. They never call a real LLM: `tests/conftest.py` clears the keys.

| File | Tests | Covers | Last run |
| --- | --- | --- | --- |
| `test_captions.py` | 21 | Template captions; fallback to templates on a missing key, refusal, cut-off answer, bad JSON or exception; cleaning model output | Pass |
| `test_captions_gemini.py` | 14 | Provider choice, Gemini request and answer, 9 fallback cases, the `.env` loader, the POV caption colon | Pass |
| `test_hooks.py` | 12 | Track shape; 3 hooks of 8–15 s; hooks land on choruses; analysis speed; bad, short, too large and missing uploads; pinned hooks | Pass. `test_fast_enough` depends on machine speed and failed once |
| `test_jobs.py` | 10 | Full job flow, subset of hooks, failed and partly failed jobs, a second POST, error shape, 409 before any job, freezing the demo cache | Pass |
| `test_scoring.py` | 15 | Score bounds and sum, zero length, no cuts, caption points, reason and explanation wording | Pass |
| `test_smoke.py` | 3 | Health, error shape for unknown routes, CORS for Vercel previews | Pass |
| `test_variants.py` | 12 | Paths, missing b-roll, cut points, one render per style, hook near the end, 9 renders in parallel, timing benchmark | 6 pass, 5 fail (no `drawtext`), 1 skipped (`HOOKLAB_BENCH=1` runs it) |

`api/scripts/smoke.sh` calls the API the way the site does: health, CORS preflight, the demo track and
job from the cache, error shapes and, given an audio file, a live upload and render. Last run: 17 pass,
1 fail (the live render, no `drawtext`).

<details>
<summary>All 87 pytest tests</summary>

**test_captions.py** (21)
- test_template_shape_words_and_differs_per_hook
- test_template_tolerates_missing_track_fields
- test_no_api_key_uses_template_without_calling
- test_no_client_uses_template
- test_refusal_uses_template
- test_max_tokens_uses_template
- test_malformed_json_uses_template (5 inputs)
- test_missing_pair_uses_template
- test_empty_caption_counts_as_missing
- test_exceptions_use_template (3 exceptions)
- test_never_raises_on_bad_track
- test_valid_response_is_used_and_request_is_right
- test_sanitizes_model_output
- test_uses_text_after_server_side_fallback
- test_subset_of_hooks

**test_captions_gemini.py** (14)
- test_provider_choice
- test_valid_gemini_response_is_used_and_request_is_right
- test_gemini_problems_fall_back_to_templates (9 cases)
- test_no_key_never_calls_gemini
- test_env_file_loader
- test_pov_caption_gets_colon

**test_hooks.py** (12)
- test_track_shape
- test_hooks_follow_contract
- test_hooks_land_on_choruses
- test_fast_enough
- test_get_track_roundtrip
- test_audio_is_served
- test_unknown_track_404
- test_bad_audio_rejected
- test_too_short_rejected
- test_too_large_rejected
- test_missing_file_uses_error_shape
- test_pins_choose_hooks_but_keep_contract

**test_jobs.py** (10)
- test_full_flow
- test_no_body_and_subset
- test_job_failure
- test_captions_failure_fails_job
- test_partial_failure_keeps_good_variants
- test_second_post_returns_running_job_and_hides_old_results
- test_errors_use_contract_shape
- test_results_409_before_any_job
- test_freeze_and_demo_job
- test_freeze_refuses_unfinished_track

**test_scoring.py** (15)
- test_perfect_variant
- test_bounds_and_sum (6 cases)
- test_length_zero_does_not_divide_by_zero
- test_no_cuts
- test_caption_points
- test_hook_offset_halves_hook_points_and_changes_wording
- test_reason_names_two_strongest_by_share_of_max
- test_explain_with_others
- test_explain_single_variant_and_tie
- test_points_wording

**test_smoke.py** (3)
- test_health
- test_unknown_route_uses_error_shape
- test_cors_allows_vercel_preview_and_blocks_others

**test_variants.py** (12)
- test_paths_anchored_to_api_folder
- test_no_broll_is_a_clear_error
- test_cut_points_without_beats (lyric, punch, pov)
- test_cut_points_follow_beats
- test_render_style (lyric, punch, pov): fail without `drawtext`
- test_hook_near_end_gives_valid_shorter_file: fails without `drawtext`
- test_nine_variants_parallel: fails without `drawtext`
- test_bench_nine_variants: skipped unless `HOOKLAB_BENCH=1`

</details>

## Gaps

What no test covers yet, most important first.

1. **The deployed site.** Nothing runs against the Vercel link and the Railway API, so CORS for the real
   Vercel domain, mixed content and `PUBLIC_BASE_URL` in media links are unchecked. Before Check 2, run
   `smoke.sh` against Railway with `ORIGIN` set to the Vercel domain, then do the six clicks on the
   Vercel link.
2. **Other browsers and the stage setup.** Only headless Chrome runs: no Safari, Firefox or real phone,
   and no run on the stage laptop with the projector. Do one manual pass on the stage machine.
3. **The runner itself.** It is not in the repo, so only David can run it, there is no CI, and a reboot
   can delete it. Moving it to `web/tests/` needs no new dependency (Node built-ins and Chrome).
4. **Unit tests in `web/`.** `lib/api.ts` (error parsing, URL clean-up, timeouts) and `lib/mock.ts` are
   tested only through the browser. Low priority now; Node's built-in test runner could cover them
   without a new dependency.
5. **Visual changes.** Screenshots are saved but not compared with a baseline, so a layout change needs
   a human look.
6. **Accessibility.** There is a visible focus ring, but no automated audit, contrast check or
   screen-reader pass. Low priority for a stage demo.
7. **Render speed.** "9 variants in under 60 s" (API-13) cannot run until `drawtext` is installed.
8. **Sound.** Whether a hook starts on the right beat, and whether every clip has sound, needs a person
   listening.
9. **Animations against the real backend.** The animation cases use mock data only. With the real
   backend the demo job is `done` at once, so the results end the 150 ms exit early, a path mock data
   never takes. Run `run.sh real` before Check 2. Smoothness is measured only in headless Chrome on
   David's Mac; check it by eye on the stage laptop and projector.
10. **Pressing 1 in the very first frame of the hooks screen.** Before wavesurfer has made its regions
    (about 20–30 ms), card 1 turns active but no audio plays. This was already the case before the
    animations, and a person can hardly press that fast. ANIM-05 presses at 100 ms and passes.

## Checks a person does

- Look through `out/screenshots/` after each run.
- Listen: each hook starts at the right moment; every clip has sound.
- On the venue projector: the colors hold up and everything reads from 4 m.
- Time the six clicks at Check 2.
- Once the QR exists: scan it with a phone on the venue network.

## When to run what

| When | Run |
| --- | --- |
| Before every push to `main` | Quick checks, then `run.sh static mock` |
| After a backend change, and before Check 2 | Full `run.sh` |
| Before going on stage | Full `run.sh`, the checks above, and the six clicks on the stage laptop |
