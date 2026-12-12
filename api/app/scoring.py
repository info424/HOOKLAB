# app/scoring.py — heuristic, explainable, same for everyone. Not "predicted views".
from .model import DEFAULT as DEFAULT_MODEL

MAX = {"hook": 30, "length": 25, "cut_density": 25, "caption": 20}


def _band(x, lo, hi, full, slope):
    """Full points inside [lo, hi], minus `slope` per unit of distance to the nearest edge."""
    if lo <= x <= hi:
        return full
    return max(0, round(full - slope * min(abs(x - lo), abs(x - hi))))


def _clamp(v, hi):
    return int(max(0, min(hi, v)))


def _caption_points(caption):
    words = len((caption or "").split())
    if words == 0:
        return 0                      # no text burned on the video
    if 3 <= words <= 8:
        return 20
    return 12 if words <= 12 else 5


def score(hook, n_cuts, length, caption, hook_offset=0.0, *,
          caption_points=None, model=None, video_score=None):
    """v2 keywords (all optional; omitted = v1 behaviour):
    caption_points: precomputed caption part (rubric total, 0-20), replaces the word-count rule.
    model: scoring-model params from app/model.py (bands, hook factors; caption weights are applied by the
           caller via rubric.apply -> caption_points). None = model.DEFAULT, i.e. exactly the v1 numbers.
    video_score: 0-100 score of the paired video segment; the hook part becomes 60% audio + 40% video.
    """
    m = model or DEFAULT_MODEL
    hook_score = max(0.0, min(100.0, float(hook.get("score", 0) or 0)))
    if video_score is not None:
        hook_score = 0.6 * hook_score + 0.4 * max(0.0, min(100.0, float(video_score)))
    density = (n_cuts / length) if length and length > 0 else 0.0
    b = {
        "hook": round((m["hook_factor"] if hook_offset <= 1.0 else m["late_hook_factor"]) * hook_score),
        "length": _band(length or 0, *m["length_band"], m["length_full"], m["length_slope"]),
        "cut_density": _band(density, *m["density_band"], m["density_full"], m["density_slope"]),
        "caption": _caption_points(caption) if caption_points is None else caption_points,
    }
    b = {k: _clamp(v, MAX[k]) for k, v in b.items()}
    total = sum(b.values())
    parts = {"hook": "hook puternic din prima secundă" if hook_offset <= 1.0 else "hook puternic",
             "length": "durată potrivită", "cut_density": "tăieturi pe ritm", "caption": "text scurt"}
    # Rank parts by share of their own maximum; ties keep the order hook, length, cut_density, caption.
    best = [parts[k] for k, _ in sorted(b.items(), key=lambda kv: -kv[1] / MAX[kv[0]])[:2]]
    return total, b, f"Puncte forte: {best[0]} și {best[1]}."


def _pts(n):
    """Romanian plural: '1 punct', '15 puncte', '88 de puncte'."""
    n = int(n)
    if n == 1:
        return "1 punct"
    return f"{n} puncte" if n == 0 or 1 <= n % 100 <= 19 else f"{n} de puncte"


def _hook_of(v):
    return v.get("hook_id") or str(v.get("variant_id", "")).split("-")[0]


def explain(winner, others):
    w = winner["score_breakdown"]
    first = f"Varianta {winner['variant_id']} a câștigat cu {_pts(winner['score'])}"
    if others:
        gap = winner["score"] - others[0]["score"]
        nxt = others[0]
        if gap > 0:
            first += f", cu {_pts(gap)} peste următoarea. "
        elif _hook_of(nxt) != _hook_of(winner):
            first += f". La același scor cu {nxt['variant_id']}, câștigă pentru că pornește din hook-ul mai puternic. "
        else:
            first += f". La același scor cu {nxt['variant_id']}, câștigă stilul mai alert pentru primele secunde. "
    else:
        first += ", singura variantă generată. "
    return (first
            + f"Hook {w['hook']}/30, durată {w['length']}/25, ritm de tăiere {w['cut_density']}/25, "
              f"text {w['caption']}/20. "
            + "Asta e varianta pe care o postezi prima.")
