# Open points

Known issues we decided to leave for now. Add an owner and a date when you pick one up.

## Stage demo notes (Andrei · David · Daniel)

**Status:** open (written 2026-12-12). Read before the rehearsals at hour 18.

Live API: `https://api-production-9910be19.up.railway.app` (Railway, project `hooklab-api`).

1. **Use "Folosește piesa demo" on stage.** It loads SOS from the cache and the results come back
   instantly. A live upload works, but on Railway the 9 variants take **55–76 s** (5 runs measured,
   target < 60 s). On Daniel's laptop they take ~10 s. If you upload live, talk over the progress
   bar: clips appear one by one. Railway's shared CPU is the bottleneck, and the only reliable fix
   is more vCPU in the Railway dashboard (2–4 vCPU, may cost money).
2. **Only the demo track has Andrei's hooks.** The demo cache uses the hand-picked hooks 0:13,
   1:53 and 2:16 (first chorus, the section at 1:53, second chorus). A live upload of the same SOS file uses the
   detector, which picks about 2:16, 2:30 and 3:16 (the same chorus repeated). If you show a live
   upload, don't promise the same hooks.
3. **Don't redeploy close to the pitch.** While Railway swaps deployments, requests can get
   `502 Application failed to respond` for a minute. Code freeze is hour 18; after that, deploy
   only if Andrei asks, and never in the last hour.
4. **Live uploads don't survive a restart.** Jobs live in memory and the Railway disk is
   ephemeral, so a restart or redeploy loses uploaded tracks. The demo track is in the image
   and always survives.
5. **Vercel is connected.** Public site: `https://hooklab-inky.vercel.app` (Vercel team
   `teamfs-projects`, project `hooklab`, deployed from `web/` with `vercel deploy --prod`).
   `NEXT_PUBLIC_API_URL` points to the Railway API and `NEXT_PUBLIC_USE_MOCK=0` (Production and Preview).
   CORS on Railway allows it through the `hooklab-*.vercel.app` pattern. Vercel only builds a deploy if
   the latest commit's author email is a member of the team, so commit with that email before deploying.
6. **Hook times in the UI: fixed 2026-12-12.** Times now round to the nearest second (12.98 s shows as
   0:13, matching Andrei's timestamps).
7. **Fallbacks if things break on stage:** the "Folosește piesa demo" button, then the API on
   Daniel's laptop through `cloudflared` (`./dev.sh`, then `cloudflared tunnel --url http://localhost:8000`,
   see `api/DEPLOY.md`), then Andrei's recorded backup video.

## Variant scores sit close together (backend · Daniel)

**Status:** accepted for now (decided 2026-12-12). Revisit after the demo if there's time.

On the SOS demo run, all 9 variants scored between 94 and 98. Length, cut density and caption length
are near their maximum for almost every variant, so only the hook part (27–28/30) and small cut-density
differences separate them. The ranking still works and ties are broken by hook rank, then style
(punch > pov > lyric), but the winner panel shows a gap of 0–1 points.

Ideas if we come back to it:
- Spread the hook component: use the hook's rank as well as its raw score.
- Score style fit per hook label, e.g. punch suits a Drop and lyric suits a Refren.
- Use a stricter ideal range for length and cut density per style.

Any change must keep `score == sum(score_breakdown)` and the max values from `CONTRACT.md`.

## v2 known limits (Daniel · David · Andrei)

**Status:** open (written 2026-12-12). Read before the rehearsals.

1. **`/api/model` is global state on a public backend.** There is one active model for everyone. Anyone who
   has the live site can upload a CSV or reset the model, including during the pitch. A new model only changes
   scores when someone calls "rescore" (`POST /api/tracks/{id}/rescore`) explicitly; `DELETE /api/model`
   restores the exact default. Before going on stage: `curl -X DELETE <API>/api/model`, then load the demo
   track and check the scores are the default ones.
2. **Railway's disk is wiped on redeploy.** Uploaded videos, edited captions and uploaded models are lost then.
   Only the frozen demo data in `cache/demo` survives. Don't redeploy between rehearsal and stage.
3. **`GEMINI_API_KEY` must be set in Railway.** Without it, captions come from templates and caption scores
   use the rules fallback, shown as "scor euristic". After a deploy, edit one caption on the live site and check
   that "scor euristic" is not shown.
4. **Small data only shrinks.** With 3–30 videos the adapted model only moves part of the way from the
   default toward the data (confidence `n / (n + 10)`). Fewer than 3 usable rows keeps the default. Don't
   present it as "learned what goes viral".
5. **Part maxima are fixed in this version.** Hook 30, length 25, cut density 25, caption 20 stay as in
   `CONTRACT.md`. The model changes how points are earned inside each part, not the maxima. Learned part
   weights are the scale-up step and need a contract change.
6. **The demo track is shared, but resets.** Every visitor uses the same `demo` track. A caption edit or a
   rescore on it is visible to others until the next "Generează" on the demo (which restores the frozen
   cache) or a server restart. Video upload on the demo is refused, and dragging a demo segment re-scores it
   without saving. On stage: press D, then G once before the first edit.
7. **The demo video is the approved concert clip.** Seconds 22–40 of `concert_raw_02_small.mp4` (16:9),
   approved for the demo by the user on 2026-12-12; the desktop and YouTube screen-recording part before 22 s
   is never used. It is center-cropped to 9:16, so the festival's bottom-center banner stays in every clip.
   The 3 demo segments overlap on purpose (0–10, 4–14, 8–18 s), so neighbouring clips share some shots.
   Rebuild with `api/scripts/make_concert_demo.py`.
8. **Known races, not fixed.** A new generation can start while a caption edit is still rendering, and
   video analyses have no concurrency cap (about 400 MB of memory per 180 s upload). Editing a caption after
   moving a segment re-cuts only that clip; the other clips keep the old segment until the next generation.
9. **Not fixed from the final review (low risk for the demo).**
   - A failed re-render after a caption edit is only stated at the end of the variant's reason; the card
     doesn't show it prominently.
   - Uploads sent without a Content-Length header (chunked) skip the early 413; deeply nested JSON gives 500.
   - A ~30 s uploaded video gets three 5 s segments even though three 10 s windows would fit (costs length points).
   - Freeze only after `DELETE /api/model` + rescore: freezing a rescored track drops the model fields but keeps
     the adapted scores.
   - Landscape proxies are now up to 1080–1280 px high; a long landscape upload on Railway may hit the 150 s
     analysis timeout. Prefer clips under a minute on stage.

## Beach Please Wrapped (Daniel · David · Andrei)

**Status:** live on main (447e99b), deployed with `WRAPPED_LLM=0` on Railway (2026-12-12).

1. **Names used with permission.** The team has the OK to use the "Beach, Please!" name and "5GANG" in Wrapped
   (user confirmation, 2026-12-12). The lineup times, stages and the other acts are test data ("date de test").
2. **Placeholder content.** `api/assets/wrapped/lineup.json`, `personas.json` and the 3 clips in
   `api/assets/wrapped/clips/` (wide shots of the approved concert footage, no recognizable faces) are
   placeholders for Andrei to replace. After replacing, run `api/scripts/make_wrapped_cache.py` and commit.
3. **Settings for the stage (Railway variables).**
   - `WRAPPED_LLM=0` makes every fan Wrapped use the fixed texts, so audience traffic never touches the Gemini
     quota the pitch needs for captions. Default: on, capped at `WRAPPED_LLM_PER_MIN=6` calls per minute.
   - `WRAPPED_MAX_RENDERS` (default 2): renders at once; above it, fans get the pre-rendered persona video.
   - `WRAPPED_KEEP` (default 150): only the newest fan Wrapped are kept on disk (~3 MB each).
4. **Stage shortcut.** Nickname `andrei` returns the cached demo Wrapped instantly.
5. **Speed on Railway.** A full Wrapped render takes about 20 s on Railway (about 1–3 s on the laptop). With
   `WRAPPED_MAX_RENDERS=2`, an audience burst mostly gets the instant persona videos, and each full render
   competes with HOOKLAB's own encodes. On stage, use the `andrei` shortcut for click 7.
6. **Known limits.** Wrapped ids are 6 hex characters, so another fan's Wrapped (nickname, stats, video) can be
   found by guessing; emails and phone numbers are refused, so the exposure is low. There is no bad-word filter
   on nicknames, and the nickname is burned on a video that carries the festival name.

## Railway memory and timing (Daniel)

**Status:** open (written 2026-12-12). The container has 953 MB of memory; `GET /api/ai` shows `mem_mb`.

1. **Song analysis is the biggest user.** One song upload alone peaks at about 837 MB on Railway, so two song
   uploads at the same moment could restart the container (browser: "Nu pot contacta serverul", Railway: 502).
   On stage, upload one song at a time, or use the demo track.
2. **Video uploads are fixed.** A landscape 1080p upload used to restart the API (one ffmpeg pass with three
   outputs on Railway's ffmpeg 7.1). Since f3b62e7 / 1575759 it is three linear passes with a center-crop proxy
   and capped threads (`VIDEO_FF_THREADS`, default 2); the 40 s concert file uploads in about 17 s, peak 779 MB.
3. **Slow on Railway.** 9 clips from an uploaded video take about 52 s; a full Wrapped render about 20 s.

