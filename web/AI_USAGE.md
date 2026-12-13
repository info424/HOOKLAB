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

## Beach Please Wrapped (2026-12-12)

- The `/wrapped` page (set picker, generating screen, story slides, share screen with QR) and the
  "Trimite hook-ul la fani" link in the winner panel were written by a Claude Code agent (`claude-opus-5-5`).
- The lineup shown is test data, labelled "date de test" in the UI. No artist photos, logos or likeness.
- The share video carries the backend's visible `ai_label` ("Generat cu AI · HOOKLAB").

- Motion pass: Claude adapted animation recipes from video-shotcraft (https://github.com/Vincentwei1021/video-shotcraft, Apache-2.0) into CSS and the Web Animations API.
- Look and carousel: Claude restyled the UI after the Beach Please site's palette (near-black, green accent; Anton and Montserrat from Google Fonts, no Beach Please logo, fonts or images) and adapted video-shotcraft's "carousel-3d" for the 9 finished clips.
