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
