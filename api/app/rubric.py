"""v2 caption rubric: the shared hand-off between captions (agent A) and the scoring model (agent C).

Who owns what:
- A (captions.py) produces *fractions*: {key: 0.0..1.0}, how well a caption meets each criterion.
  Both the Gemini scorer and the rules fallback return fractions. Store them in variant["facts"]["caption_fracs"].
- C (model.py) owns the *weights*: {key: max points}, summing to 20, each >= 1. The default is DEFAULT_WEIGHTS;
  an adapted model passes its own via model["caption_weights"].
- apply(fracs, weights) is the only place points are computed, so sum(points) == total <= 20 always holds
  under any model, and re-scoring with new weights needs no LLM call.
"""
CRITERIA = [  # (key, Romanian label, evidence)
    ("curiosity", "Curiozitate cu un detaliu concret", "indirect"),
    ("emotion", "Încărcătură emoțională", "indirect"),
    ("address", "Vorbește direct cu privitorul", "weak"),
    ("brevity", "Scurt și ușor de citit", "indirect"),
    ("fit", "Se potrivește cu momentul din piesă", "assumption"),
]
KEYS = [k for k, _, _ in CRITERIA]
DEFAULT_WEIGHTS = {"curiosity": 6, "emotion": 4, "address": 3, "brevity": 4, "fit": 3}
TOTAL = 20


def normalize_weights(weights):
    """Integer weights, each >= 1, summing to exactly 20 (largest remainder)."""
    w = {k: max(1.0, float((weights or DEFAULT_WEIGHTS).get(k, DEFAULT_WEIGHTS[k]))) for k in KEYS}
    s = sum(w.values())
    raw = {k: TOTAL * v / s for k, v in w.items()}
    out = {k: max(1, int(raw[k])) for k in KEYS}
    for k in sorted(KEYS, key=lambda k: -(raw[k] - int(raw[k]))):
        if sum(out.values()) >= TOTAL:
            break
        out[k] += 1
    while sum(out.values()) > TOTAL:  # only if the floor of 1 pushed it over
        k = max(KEYS, key=lambda k: out[k])
        out[k] -= 1
    return out


def apply(fracs, weights=None):
    """fracs {key: 0..1} -> (criteria list in contract shape, total). Each point is clamped to its max."""
    w = normalize_weights(weights)
    criteria = []
    for key, label, evidence in CRITERIA:
        f = min(1.0, max(0.0, float((fracs or {}).get(key, 0.0) or 0.0)))
        pts = int(max(0, min(w[key], round(f * w[key]))))
        criteria.append({"key": key, "label": label, "points": pts, "max": w[key], "evidence": evidence})
    return criteria, sum(c["points"] for c in criteria)
