"""v2 contract additions are optional and validate (CONTRACT.md 'v2 additions')."""
import json

from app import models, scoring, store


def test_v1_demo_still_valid_without_v2_fields():
    t = store.load("demo", "track.json")
    r = store.load("demo", "results.json")
    assert models.Track(**t).track_id == "demo"  # the demo now carries a v2 video (agent B); still validates
    res = models.Results(**r)
    assert res.model is None                      # the frozen demo starts on the default model
    for v in res.variants:                        # v2 demo: rubric caption scores, consistent with the part
        assert v.caption_analysis is not None
        assert sum(c.points for c in v.caption_analysis.criteria) == v.score_breakdown.caption


def test_v2_shapes_validate():
    crit = [{"key": k, "label": "x", "points": p, "max": m, "evidence": "indirect"}
            for k, p, m in [("curiosity", 5, 6), ("emotion", 3, 4), ("address", 2, 3), ("brevity", 4, 4), ("fit", 2, 3)]]
    ca = models.CaptionAnalysis(criteria=crit, reason="x", source="rules", edited=True)
    assert sum(c.points for c in ca.criteria) == 16
    seg = {"segment_id": "v1", "start_sec": 1.0, "end_sec": 9.0, "score": 70, "label": "x", "reason": "x",
           "breakdown": {"motion": 30, "change": 20, "quality": 10, "opening": 10}}
    tv = models.TrackVideo(video_url="u", duration_sec=60.0, filmstrip_url="f", filmstrip_frames=20,
                           activity=[0.5] * 400, segments=[seg] * 3)
    assert len(tv.activity) == 400
    m = models.ModelInfo(kind="adapted", n_videos=24, confidence=0.71, changes=["x"], sample=True)
    assert json.loads(m.model_dump_json())["kind"] == "adapted"


def test_score_v2_keywords_keep_invariants():
    hook = {"score": 80}
    base = scoring.score(hook, 9, 10.0, "trei patru cinci cuvinte")
    assert base == scoring.score(hook, 9, 10.0, "trei patru cinci cuvinte", caption_points=None, model=None)
    total, b, _ = scoring.score(hook, 9, 10.0, "x", caption_points=13)
    assert b["caption"] == 13 and total == sum(b.values())
    total, b, _ = scoring.score(hook, 9, 10.0, "x", caption_points=99, video_score=0)
    assert b["caption"] == 20 and b["hook"] == round(0.30 * 48) and total == sum(b.values())


def test_rubric_apply_sums_and_clamps():
    from app import rubric
    for w in (None, {"curiosity": 12, "emotion": 1, "address": 1, "brevity": 5, "fit": 1},
              {"curiosity": 0, "emotion": 0, "address": 0, "brevity": 0, "fit": 0}):
        nw = rubric.normalize_weights(w)
        assert sum(nw.values()) == 20 and min(nw.values()) >= 1
        for fr in ({}, {k: 1.0 for k in rubric.KEYS}, {k: 7 for k in rubric.KEYS}, {"curiosity": 0.5}):
            crit, total = rubric.apply(fr, w)
            assert total == sum(c["points"] for c in crit) <= 20
            assert all(0 <= c["points"] <= c["max"] for c in crit)
