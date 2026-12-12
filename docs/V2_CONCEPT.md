# HOOKLAB v2: from a predicted winner to a measured one

Notes for Andrei's slides. Explanations are in English; lines meant to be said or shown on stage are in
Romanian. In the app, press `L` (or the "Cum învață" button) to open the feedback-loop view.

## What v2 shows

v1 takes a song, finds 3 hooks, renders 9 vertical clips over the team's b-roll and scores them with a fixed,
explainable rule. v2 adds four things:

1. **Editable captions with a re-score.** The user edits a caption, presses "Recalculează", and the caption
   part (20 points) is scored on a 5-criterion rubric by an LLM (Gemini or Claude), with a rules-based
   fallback marked "scor euristic". The clip is re-rendered with the new text.
2. **The user's own video.** Upload a video (with a rights checkbox). HOOKLAB proposes 3 scored segments on a
   timeline above the audio waveform; the user can drag a segment and it is re-scored instantly.
3. **Default model vs model adapted to data.** Without data, a default scoring model. Upload a CSV of real
   results (our template, or the labelled sample file with made-up data) and the model adapts; every score is
   recomputed and the app lists in Romanian what changed.
4. **The feedback loop** (`L`): generate → post top 3 → check after a set time → learn → next batch.

> Stage line: „Azi HOOKLAB îți spune ce clip să postezi primul. Cu datele tale, învață ce funcționează
> pentru tine.”

## Stage order: idea → how it works in practice → the working app

1. **Idea** (one slide). Artists post blind. HOOKLAB picks the hook, makes the clips and tells you which to post
   first, and why.
   > „Încarci piesa. Primești hook-ul, 9 clipuri și pe cel de postat primul.”
2. **How it works in practice** (open the loop view with `L`). Walk the circle once:
   > „Generăm 9 clipuri. Postezi primele 3. După 48 de ore te uiți la cifre. Le încarci înapoi și HOOKLAB
   > învață ce merge la publicul tău. Următorul lot pornește de acolo.”

   Point at the legend: solid boxes are already in the app, dashed boxes are the plan after the demo.
   > „Ce e cu linie plină merge azi. Ce e punctat e planul de după demo.”
3. **The working app.** The v1 6-click script, then the optional second act: edit a caption and re-score,
   drag a video segment, load the sample CSV and watch the scores move.
   > „Datele astea sunt inventate, ca exemplu. Cu datele tale reale, modelul se mută spre ce a mers la tine.”

## What is real today and what is a concept

| Step | Already in HOOKLAB (solid) | Concept, after the demo (dashed) |
| --- | --- | --- |
| Generate | 3 hooks × 3 styles = 9 clips; 3 scored video segments from the user's video; explainable score in 4 parts | – |
| Post top 3 | download the clip, copy the post text; edit a caption and re-score it | posting automatically to platforms |
| Check after a set time | the user types the numbers into our CSV template | API ingestion from the platforms |
| Learn | CSV upload adapts the model ("măsoară → învață" through a CSV) | per-account models; pooling across accounts and songs |
| Next batch | rescore every variant under the active model, no re-render | – |

## Scale-up path

1. **API ingestion instead of CSV.** Pull views, watch time and completion from the platforms' APIs after the
   set time, instead of the user typing them. Per-second retention exists in TikTok's Business API, not as a
   documented creator file export, so the CSV template is the honest path for now.
2. **Per-account models.** The model is already stored behind `load_model(account_id="default")`, so one model
   per artist account is a storage change, not a redesign.
3. **Pooling across accounts and songs.** First, shrinkage toward a shared prior: a small account starts from
   what worked across all accounts and moves toward its own data as it posts more. Later, learned weights for the
   four parts (today fixed at 30/25/25/20). That second step needs a contract change, because the part maxima are
   part of the API contract.
4. **Object storage and a database instead of the ephemeral disk.** Today uploads, edited captions and the
   uploaded model live on Railway's disk, which is wiped on redeploy.
5. **A job queue instead of the in-memory pool.** Today jobs run in a `ThreadPoolExecutor(3)` inside the API
   process and are lost on restart. A queue with workers survives restarts and scales the rendering.

## What we may and may not claim

| We may say | We must not say |
| --- | --- |
| The score is an **explainable heuristic** („euristică explicabilă”), with the reason for each part. | That the score predicts views, or any „vizualizări estimate”. |
| The caption rubric draws on headline and sharing research (curiosity with a concrete detail, high-arousal emotion, short reading time). The evidence is indirect: it comes from news headlines, not short-video captions or Romanian. | „63% din vizionări se decid în primele 3 secunde” or „40% se uită fără sunet”: neither was found on a primary TikTok page. |
| The weights (parts and video signals) are **ours**, and the app labels them so. | That a study ranks which video signal predicts engagement. None was found. |
| The user fills in **our CSV template** with their own results. | That TikTok exports a per-video CSV for creators. No official page documents one. |
| With 3–30 videos the adapted model only **shrinks toward the default**, and shows its confidence. | That the model „learned what goes viral” from a handful of videos. |
| The sample CSV is **made-up data**, labelled as such. | That the sample shows real results. |
| Captions and caption scores use an LLM (Gemini or Claude), with a rules fallback. No AI voice or likeness; the b-roll is filmed by the team. | – |

> Stage line if asked about accuracy: „Nu promitem vizualizări. Îți arătăm de ce un clip are scorul lui și,
> cu datele tale, cum se mută scorul.”
