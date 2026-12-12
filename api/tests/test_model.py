"""v2 scoring model (app/model.py), the /api/model routes and POST /api/tracks/{tid}/rescore.

All writes go to a temp store.DATA with a copy of cache/demo; the committed cache/demo must stay
byte-for-byte unchanged.
"""
import hashlib
import json
import random
import shutil

import pytest
from fastapi.testclient import TestClient

from app import jobs, model, rubric, scoring, store, variants
from app.main import app

client = TestClient(app)
MAX = scoring.MAX
SAMPLE = (store.ROOT / "assets" / "sample" / "hooklab-sample.csv").read_bytes()
TEMPLATE = (store.ROOT / "assets" / "sample" / "hooklab-template.csv").read_bytes()
HEADER = "variant_id,caption_text,duration_sec,views,avg_watch_seconds,completion_rate"


def _cache_digest():
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(store.CACHE.iterdir())}


CACHE_BEFORE = _cache_digest()


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DATA", tmp_path / "data")
    shutil.copytree(store.CACHE, store.DATA / "demo")
    yield store.DATA


def check(total, b):
    assert set(b) == set(MAX)
    assert all(isinstance(v, int) and 0 <= v <= MAX[k] for k, v in b.items()), b
    assert total == sum(b.values())


def rows(n, seed=1):
    rnd = random.Random(seed)
    caps = ["la 3 dimineața în metrou", "tu ai simțit asta?", "piesa asta e altceva", "ora 2 pe balcon"]
    return [{"variant_id": f"c{i}", "caption_text": caps[i % 4], "duration_sec": rnd.choice([8, 10, 12, 15, 20]),
             "views": 1000, "avg_watch_seconds": 5.0, "completion_rate": rnd.random(),
             "cuts_per_sec": rnd.uniform(0.3, 2.0), "skip_3s_rate": rnd.uniform(0.2, 0.6)} for i in range(n)]


# ------------------------------------------------------------------ default params == v1 scoring
def test_default_reproduces_demo_scores():
    t, r = store.load("demo", "track.json"), store.load("demo", "results.json")
    hooks = {h["hook_id"]: h for h in t["hooks"]}
    for v in r["variants"]:   # the v2 demo stores its re-score inputs in facts
        f, h = v["facts"], hooks[v["hook_id"]]
        cap = sum(c["points"] for c in v["caption_analysis"]["criteria"])
        for m in (None, model.DEFAULT, model.default_params()):
            total, b, reason = scoring.score(h, f["n_cuts"], f["length"], v["caption"], f["hook_offset"],
                                             caption_points=cap, model=m, video_score=f.get("video_score"))
            assert (total, b, reason) == (v["score"], v["score_breakdown"], v["reason"])


def test_default_equals_none_on_random_inputs():
    rnd = random.Random(3)
    for _ in range(500):
        args = ({"score": rnd.uniform(-10, 120)}, rnd.randint(0, 40), rnd.uniform(-1, 40), "un doi trei patru")
        off = rnd.choice([0.0, 0.5, 2.0])
        assert scoring.score(*args, hook_offset=off) == scoring.score(*args, hook_offset=off, model=model.DEFAULT)


def test_invariants_under_default_and_adapted():
    adapted, info = model.fit(model.parse_csv(SAMPLE), sample=True)
    assert adapted != model.DEFAULT
    rnd = random.Random(5)
    for _ in range(1000):
        m = rnd.choice([None, model.DEFAULT, adapted])
        fr = {k: rnd.uniform(-0.5, 1.5) for k in rubric.KEYS}
        crit, cp = rubric.apply(fr, (m or model.DEFAULT)["caption_weights"])
        assert cp == sum(c["points"] for c in crit) <= 20
        total, b, _ = scoring.score({"score": rnd.uniform(-10, 130)}, rnd.randint(0, 50), rnd.uniform(-2, 60),
                                    "x", hook_offset=rnd.choice([0.0, 3.0]), model=m,
                                    caption_points=rnd.choice([None, cp, 99]),
                                    video_score=rnd.choice([None, rnd.uniform(-5, 120)]))
        check(total, b)


# ------------------------------------------------------------------ fit
def test_fit_zero_and_two_rows_keep_default():
    for n in (0, 2):
        p, info = model.fit(rows(n))
        assert p == model.DEFAULT
        assert info["kind"] == "default" and info["n_videos"] == 0 and len(info["changes"]) == 1


def test_fit_thirty_rows_bounded():
    p, info = model.fit(rows(30))
    assert info["kind"] == "adapted" and info["n_videos"] == 30 and info["confidence"] == 0.75
    assert info["changes"] and all(isinstance(s, str) and s.endswith(".") for s in info["changes"])
    (lo, hi), (dlo, dhi) = p["length_band"], p["density_band"]
    assert abs(lo - 7) <= 3 and abs(hi - 15) <= 3 and hi - lo >= 2
    assert abs(dlo - 0.5) <= 0.3 + 1e-9 and abs(dhi - 1.5) <= 0.3 + 1e-9 and dhi > dlo
    w = p["caption_weights"]
    assert sum(w.values()) == 20 and min(w.values()) >= 1
    assert all(abs(w[k] - rubric.DEFAULT_WEIGHTS[k]) <= 3 for k in rubric.KEYS)
    assert 0.10 <= p["late_hook_factor"] <= 0.15


def test_parse_tolerant_headers_semicolon_decimal_comma():
    raw = ("# comentariu\nID Varianta;Text;Durata (s);Vizualizări;Timp mediu vizionare;Rata de finalizare;Skip 3s\n"
           "a;la 3 noaptea;9,5;1 200;5,2;55%;30\nb;salut;12;800;4;40;45\n").encode("utf-8")
    r = model.parse_csv(raw)
    assert r[0]["duration_sec"] == 9.5 and r[0]["views"] == 1200 and r[0]["completion_rate"] == 0.55
    assert r[1]["skip_3s_rate"] == 0.45


def test_sample_story():
    p, info = model.fit(model.parse_csv(SAMPLE), sample=True)
    assert info["kind"] == "adapted" and info["sample"] and info["n_videos"] == 24
    assert 2 <= len(info["changes"]) <= 4
    assert p["length_band"] == [9.0, 13.0]
    assert p["caption_weights"]["curiosity"] > rubric.DEFAULT_WEIGHTS["curiosity"]
    assert SAMPLE.decode("utf-8").startswith("# DATE EXEMPLU INVENTATE")


def test_template_parses():
    r = model.parse_csv(TEMPLATE)
    assert len(r) == 1 and r[0]["retention_points"][-1] == (9.0, 0.48)


# ------------------------------------------------------------------ routes
def bad(r, status, code):
    assert r.status_code == status, r.text
    assert r.json()["error"]["code"] == code and r.json()["error"]["message"]


@pytest.mark.parametrize("body", [
    "variant_id,caption_text,duration_sec\na,b,1\n",                        # missing columns
    HEADER + "\na,text,zece,100,5,0.5\n",                                    # garbage number
    HEADER + "\n" + "a,text,10,100,5,0.5\n" * 501,                           # too many rows
    HEADER + "\n",                                                           # no rows
    "",                                                                      # empty
])
def test_bad_csv(data, body):
    bad(client.post("/api/model", files={"file": ("x.csv", body.encode(), "text/csv")}), 400, "BAD_CSV")
    assert client.get("/api/model").json()["kind"] == "default"


def test_no_file_no_sample(data):
    bad(client.post("/api/model"), 400, "BAD_CSV")


def test_too_large(data):
    big = (HEADER + "\n").encode() + b"#" * (model.MAX_BYTES + 10)
    bad(client.post("/api/model", files={"file": ("x.csv", big, "text/csv")}), 413, "TOO_LARGE")


def test_model_lifecycle_and_rescore(data):
    before = store.load("demo", "results.json")
    orig = {v["variant_id"]: (v["score"], v["score_breakdown"]) for v in before["variants"]}
    assert client.get("/api/model").json() == model.default_info()

    # default model: rescore changes nothing
    r = client.post("/api/tracks/demo/rescore")
    assert r.status_code == 200, r.text
    assert {v["variant_id"]: (v["score"], v["score_breakdown"]) for v in r.json()["variants"]} == orig
    assert all("facts" not in v for v in r.json()["variants"])

    info = client.post("/api/model", data={"sample": "1"}).json()
    assert info["kind"] == "adapted" and info["sample"] is True and info["changes"]
    assert client.get("/api/model").json() == info
    # never applied implicitly: stored results and GET results keep the default scores
    g = client.get("/api/tracks/demo/results").json()
    assert {v["variant_id"]: v["score"] for v in g["variants"]} == {k: s for k, (s, _) in orig.items()}

    res = client.post("/api/tracks/demo/rescore").json()
    assert res["model"] == info
    vs = res["variants"]
    assert any(v["score"] != orig[v["variant_id"]][0] for v in vs)
    for v in vs:
        check(v["score"], v["score_breakdown"])
        assert v["score_default"] == orig[v["variant_id"]][0]
    assert [v["score"] for v in vs] == sorted((v["score"] for v in vs), reverse=True)
    assert res["winner_variant_id"] == vs[0]["variant_id"]
    assert res["summary"]["best_score"] == vs[0]["score"]

    assert client.delete("/api/model").json() == model.default_info()
    res = client.post("/api/tracks/demo/rescore").json()
    assert {v["variant_id"]: (v["score"], v["score_breakdown"]) for v in res["variants"]} == orig
    assert [v["variant_id"] for v in res["variants"]] == [v["variant_id"] for v in before["variants"]]
    assert res["winner_variant_id"] == before["winner_variant_id"]
    assert res["explanation"] == before["explanation"]


def test_rescore_uses_caption_fracs(data):
    r = store.load("demo", "results.json")
    v = r["variants"][0]
    v["facts"] = {"n_cuts": 13, "length": 9.0, "hook_offset": 0.0, "hook_score": 90,
                  "caption_fracs": {"curiosity": 1.0, "emotion": 0.5, "address": 0.0, "brevity": 1.0, "fit": 0.5}}
    v["caption_analysis"] = {"criteria": [], "reason": "x", "source": "rules", "edited": True}
    store.save("demo", "results.json", r)
    client.post("/api/model", data={"sample": "1"})
    out = next(x for x in client.post("/api/tracks/demo/rescore").json()["variants"]
               if x["variant_id"] == v["variant_id"])
    ca = out["caption_analysis"]
    assert sum(c["points"] for c in ca["criteria"]) == out["score_breakdown"]["caption"]
    assert sum(c["max"] for c in ca["criteria"]) == 20 and ca["edited"] is True and ca["source"] == "rules"
    _, default_cap = rubric.apply(v["facts"]["caption_fracs"])
    assert out["score_default"] == 27 + 25 + 25 + default_cap   # default bands, default caption weights


def test_rescore_errors(data, monkeypatch):
    bad(client.post("/api/tracks/t_ffffff/rescore"), 404, "NOT_FOUND")
    monkeypatch.setitem(jobs.ACTIVE, "demo", "j_x")
    bad(client.post("/api/tracks/demo/rescore"), 409, "NOT_READY")
    monkeypatch.delitem(jobs.ACTIVE, "demo")
    (store.DATA / "demo" / "results.json").unlink()
    bad(client.post("/api/tracks/demo/rescore"), 409, "NOT_READY")


def test_storage_roundtrip_and_corrupt_file(data):
    p, info = model.fit(rows(30))
    model.save_model(p, info, account_id="acme")
    assert model.load_model("acme") == (p, info)
    assert model.load_model() == (model.default_params(), model.default_info())
    (store.DATA / "model.json").write_text("{nope", encoding="utf-8")
    assert model.load_model()[1]["kind"] == "default"
    with pytest.raises(ValueError):
        model.load_model("../etc")


def test_cache_demo_unchanged():
    assert _cache_digest() == CACHE_BEFORE
    assert json.loads((store.CACHE / "results.json").read_text(encoding="utf-8")).get("model") is None


def test_caption_sentence_never_credits_a_negative_criterion(monkeypatch):
    """Zero-sum rebalancing may raise a weight with negative correlation; the sentence must not credit it."""
    import numpy as np
    from app import model as m
    fr = {"curiosity": 0, "emotion": 0, "address": 0, "brevity": 0, "fit": 0}
    rows = [{"caption_text": str(i)} for i in range(30)]
    z = np.linspace(-1, 1, 30)
    def fracs(text):   # every criterion correlates negatively, curiosity least
        i = int(text)
        return {"curiosity": 1 - i / 60, "emotion": 1 - i / 29, "address": 1 - i / 29,
                "brevity": 1 - i / 29, "fit": 1 - i / 29}
    monkeypatch.setattr(m, "_caption_fracs", fracs)
    params, changes = m.default_params(), []
    m._fit_caption(params, rows, z, 0.75, changes)
    assert all("au ținut publicul mai mult" not in c for c in changes)
