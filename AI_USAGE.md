# AI usage declaration

HACKSTAGE rules ask every team to declare where AI was used. This is the whole project's list
(`web/AI_USAGE.md` has the frontend detail).

## Writing the code

- Most of the code in `api/` and `web/` was written by the team together with **Claude Code** (Anthropic,
  model `claude-opus-5-5`) during the event, starting from the team's handoff guides. The team reviewed,
  ran and tested it.
- The docs (`README.md`, `CONTRACT.md`, `OPEN_POINTS.md`, `docs/`) were drafted with Claude Code and edited
  by the team.

## AI inside the product

- **Captions.** The backend asks an LLM for Romanian on-screen captions and post text: **Gemini**
  (`gemini-3.5-flash-lite`, when `GEMINI_API_KEY` is set) or **Claude** (`claude-opus-5-5`, when
  `ANTHROPIC_API_KEY` is set). The prompt tells the model not to mention or imitate real artists.
  If there is no key or the call fails, built-in Romanian templates are used.
- **Caption scores (v2).** The same LLM scores each caption against our fixed 5-criterion rubric (curiosity
  with a concrete detail, emotion, direct address, brevity, fit with the hook). Points are clamped and summed in
  code. If the LLM is unavailable, a rules-based scorer is used and the UI shows "scor euristic".
- **No other AI.** Hook detection (librosa), video analysis (ffmpeg + numpy), rendering (ffmpeg), the scoring
  rules and the model that adapts to uploaded data are deterministic code, not AI models.

## What is not AI-generated

- No AI-generated, cloned or imitated voice, face or likeness (Art. 9.2).
- The demo song is brought by Andrei with the author's written consent.
- The b-roll is filmed by the team.
- The sample CSV (`web/public/sample/hooklab-sample.csv`) is made-up data, labelled as such.
- Mock placeholder media in `web/public/mock/` is synthetic (ffmpeg tones and coloured boxes).

## Beach Please Wrapped (2026-12-12)

- Code (`api/app/wrapped.py`, the `/wrapped` page and components) was written by Claude Code agents
  (`claude-opus-5-5`) from Andrei's plan, reviewed by a second Claude Code session and the team.
- The persona line, post text and hashtags of a fan's Wrapped come from the same provider as captions
  (Gemini `gemini-3.5-flash-lite` on Railway; Claude if only its key is set); without a key, or on any error or
  under load, they come from `api/assets/wrapped/personas.json` and fixed Romanian text.
- The persona itself is a fixed rule (not AI); stats are computed from the picked sets. The video is a montage
  of approved real concert footage (wide shots, no recognizable faces) on the track's hook: no AI-generated
  image, face or voice. Every video and page carries "Generat cu AI · HOOKLAB".
