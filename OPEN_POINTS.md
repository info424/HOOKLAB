# Open points

Known issues we decided to leave for now. Add an owner and a date when you pick one up.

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
