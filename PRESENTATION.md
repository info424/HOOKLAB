# HOOKLAB: presentation kit

4 minutes live + 3 minutes Q&A. Team Matrix, HACKSTAGE 2026. Notes are in English; text in **„…”** goes on a slide
or is said out loud, in Romanian.

## The one idea

**„Artiștii postează pe ghicite. HOOKLAB le spune ce să posteze primul, și de ce.”**

Every slide should serve that sentence. If a slide doesn't, cut it.

## Prompt for a slide tool (paste as is, then attach this file)

> Design an 8-slide, 16:9 pitch deck in Romanian for HOOKLAB, for a jury of music-label, marketing and tech people.
> Near-black background (#0A0A0A), white text, one accent: yellow #FFE600, used only for the thing to remember.
> Headlines in Space Grotesk, body in Inter. One idea per slide, at most 12 words besides the headline, numbers
> huge, plenty of empty space, readable from the back of a room. Use real screenshots of the product in place of
> stock art or icons. No photos of artists. Keep Romanian diacritics. Use only the facts in the attached file and
> invent no statistics.

## Story and slides

| Time | # | On the slide | The point to land | Visual |
| --- | --- | --- | --- | --- |
| 0:00 | 1 | **HOOKLAB** / „Ce postezi primul?” | Open on a question the jury asks every release | Logo only |
| 0:10 | 2 | „O piesă. Zeci de clipuri posibile. Care?” | Clips are made one by one and most ideas are never tested | A wall of identical blank 9:16 frames, one lit |
| 0:35 | 3 | „Piesă → 3 hook-uri → 9 clipuri → 1 de postat” | The whole product in one line | Four steps, left to right |
| 0:50 | 4 | „Live” | Stop talking about it, show it | Switch to the browser |
| 2:30 | 5 | **9** clipuri · **~6 h** de montaj economisite (estimare) | Speed, stated honestly | Two giant numbers |
| 2:50 | 6 | „Nu doar generează. Alege, explică și învață din datele tale.” | What makes it more than a clip generator | The loop screen (key `L`) |
| 3:15 | 7 | „Și pentru fani: Beach, Please! Wrapped” | Same engine, audience side: each fan gets a 15 s clip to post | Phone mock of Wrapped + QR |
| 3:40 | 8 | „Încercați-l acum.” | Leave the winning clip playing | QR to the live site |

## Demo (slide 4, about 1:40)

| Key / click | Say | Jury sees |
| --- | --- | --- |
| `D` | „O piesă intră în aplicație.” | Waveform and 3 hooks with scores |
| `1` | Nothing. Let the chorus play for 3 seconds. | The song starts at the hook |
| `G` | „Trei momente, trei stiluri: nouă clipuri.” | Clips land, the winner rises |
| Winner panel | „Nu e o ghicire: uitați de unde vine fiecare punct.” | Score, four bars, explanation |
| Play winner, copy text | „Gata de postat. Azi.” | Vertical clip with sound |

**Encore, only if ahead of time:** edit one caption and press „Recalculează”; the score moves in front of them.

## Why it wins, by judging weight

| Criterion | Our proof |
| --- | --- |
| Impact 30% | Every release gets 9 ready clips and a posting order; views fed back by CSV adjust the scoring |
| Functionality 25% | Live public site; hook detection, rendering and captions all run |
| Originality 20% | Starts from the **audio**, compares variants and explains the choice |
| Applicability 15% | No GPU, no cloned voices; exports a clip and post text a social team can use Monday |
| Presentation 10% | One sentence, one live demo, one number |

## Facts you may quote

- **Hooks:** found from energy, repetition and beat (audio analysis with librosa, no trained model).
- **Clips:** 3 hooks × 3 styles (`lyric`, `punch`, `pov`), vertical 720×1280, cut to the beat.
- **Score /100:** hook 30 + length 25 + cut rhythm 25 + text 20. Explainable rules, **not** predicted views.
- **AI:** Gemini or Claude writes captions and rates edited ones; with no key, fixed templates take over.
- **Current demo run** (SOS, checked 13 Dec): winner 91/100, average 86, 13 s recorded generation.
- **Also built:** your own video as b-roll source, editable captions, CSV-based model, feedback-loop view.
- **Stack:** Next.js on Vercel, FastAPI + ffmpeg on Railway. Live site: https://hooklab-inky.vercel.app

## Do not say

| Avoid | Say instead |
| --- | --- |
| „A găsit singur hook-urile” about the demo track | Its three hooks were **picked by hand**. Say „pe o piesă nouă le detectează automat” |
| „Prezice vizualizările” | „Îți arată de ce un clip are scorul lui.” |
| „13 secunde” about a live upload | Live on the server it takes **55–76 s**; the demo loads from cache, so say so if asked |
| „Postează automat” / „testează pe conturi reale” | Both are the plan after the demo |
| „A învățat ce devine viral” | With little data the model only moves slightly toward it; the sample CSV is made up |
| Wrapped lineup as real | Times, stages and other acts are **test data** |

## Q&A in one breath

- **„Ce e diferit de CapCut?”** „Pornim de la piesă, nu de la un video, și alegem, nu doar generăm.”
- **„Știți că scorul funcționează?”** „Nu încă. E o euristică explicabilă; datele reale o calibrează.”
- **„Drepturi?”** „Piesă cu acord, imagini proprii sau aprobate, nicio voce sau față generată.”
- **„Cine plătește?”** „Case de discuri și manageri, ca abonament sau în pachetul de lansare.”
- **„Următorul pas?”** „Views importate automat și un model per artist.”

## Before going on stage

- [ ] Written consent for „SOS” is on your phone.
- [ ] Use the demo track, and don't redeploy. Press `D`, then `G` once before editing any caption.
- [ ] Reset the scoring model: `curl -X DELETE https://api-production-9910be19.up.railway.app/api/model`
- [ ] Backup video on the desktop, sound tested. Phone hotspot ready.
- [ ] Slide colors match the site on the projector. An uncommitted green redesign exists on David's laptop: pick one look.
- [ ] Optional market figures on slide 2 (creator fees per post) are **unverified**: check the
      [NPR source](https://www.npr.org/nx-s1-5849926) first, or leave them out.
