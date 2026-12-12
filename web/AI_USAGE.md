# AI usage declaration

The team may merge this section into a root `AI_USAGE.md`.

## Frontend (`web/`)

- The scaffold and components (the 3-state screen, waveform, variant grid, winner panel, mock API layer) were written with Claude Code (`claude-opus-5-5`) during the event, starting from the team's handoff guide.
- The placeholder media in `public/mock/` was generated with ffmpeg (synthetic tones and colored boxes). It contains no AI-generated voice, face or likeness and will be replaced by the team's own assets.

## v2 additions (2026-12-12)

- The v2 frontend (caption editor and criteria, model card and badges, video timeline with draggable
  segments and the 9:16 crop preview, feedback-loop view, per-video dashboard concept, "Ecran complet")
  was written by Claude Code agents (`claude-opus-5-5`), reviewed by a second Claude Code session and the team.
- Caption scores shown in the UI come from Gemini (`gemini-3.5-flash-lite`) or, as a fallback, from
  deterministic rules ("scor euristic"). See the root `AI_USAGE.md` for the backend.
- No AI-generated voice, face or likeness. The dashboard and sample CSV numbers are made up and labelled so.
