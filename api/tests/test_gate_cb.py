"""Regression tests for the gate C/B review findings (shared demo state, locks, rescore snapshot, limits)."""
import hashlib
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import captions, main, model, store, variants

client = TestClient(main.app)
REAL_CACHE = Path(__file__).resolve().parent.parent / "cache" / "demo"


@pytest.fixture
def tmp_data(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DATA", tmp_path / "data")
    store.DATA.mkdir()
    monkeypatch.setattr(store, "CACHE", tmp_path / "cache")
    shutil.copytree(REAL_CACHE, store.CACHE)
    shutil.copytree(REAL_CACHE, store.DATA / "demo")
    monkeypatch.setattr(captions, "_CACHE", {})
    monkeypatch.setattr(captions, "_cache_loaded", False)
    monkeypatch.setattr(model, "_path", lambda account_id="default": tmp_path / "model.json")
    return store.DATA


def patch(caption, vid="h1-punch"):
    return client.patch(f"/api/tracks/demo/variants/{vid}", json={"caption": caption})


def maxima(v):
    return [c["max"] for c in v["caption_analysis"]["criteria"]] if v.get("caption_analysis") else None


def test_edit_then_sample_model_moves_every_rubric(tmp_data):
    """Fix 1: after one edit on the frozen demo, an adapted rescore re-weights ALL nine captions."""
    assert patch("când refrenul te prinde la 3 dimineața").status_code == 200
    assert client.post("/api/model", data={"sample": "1"}).status_code == 200
    r = client.post("/api/tracks/demo/rescore").json()
    ms = {tuple(maxima(v)) for v in r["variants"]}
    assert len(ms) == 1 and ms != {(6, 4, 3, 4, 3)}
    assert all(v["score"] == sum(v["score_breakdown"].values()) for v in r["variants"])


def test_edit_uses_the_rescore_snapshot_not_the_global_model(tmp_data):
    """Fix 4: a DELETE by someone else between rescore and edit must not flip this track's scores."""
    patch("primul text editat")   # frozen demo: the first edit puts all nine captions on the rubric
    client.post("/api/model", data={"sample": "1"})
    before = client.post("/api/tracks/demo/rescore").json()
    client.delete("/api/model")
    after = patch("alt text cu un detaliu la 2 noaptea", vid="h3-lyric").json()
    assert after["model"]["kind"] == "adapted"
    keep = {v["variant_id"]: v["score"] for v in before["variants"] if v["variant_id"] != "h3-lyric"}
    assert {v["variant_id"]: v["score"] for v in after["variants"] if v["variant_id"] in keep} == keep
    assert "model_params" not in after


def test_default_edit_refreshes_score_default(tmp_data):
    """Fix 9: no stale delta badge under the default model."""
    client.post("/api/tracks/demo/rescore")
    r = patch("text nou pentru refren").json()
    assert all(v["score_default"] == v["score"] for v in r["variants"] if "score_default" in v)


def test_demo_generate_starts_from_the_frozen_state(tmp_data):
    """Fix 5: one visitor's edit never becomes the next visitor's demo."""
    frozen = (store.CACHE / "results.json").read_bytes()
    patch("textul altui vizitator")
    j = client.post("/api/tracks/demo/variants", json={}).json()
    assert j["status"] == "done"
    assert (store.DATA / "demo" / "results.json").read_bytes() == frozen
    assert all(v["caption"] != "textul altui vizitator" for v in j["variants"])


def test_percent_sign_in_caption_renders(tmp_path):
    """Fix 3: drawtext must not expand '%'."""
    ff = ["ffmpeg", "-y", "-v", "error"]
    subprocess.run(ff + ["-f", "lavfi", "-i", "sine=f=220:d=20", "-ac", "1", "-ar", "22050",
                         str(tmp_path / "track.wav")], check=True)
    hook = {"hook_id": "h1", "start_sec": 1.0, "end_sec": 11.0, "score": 80}
    path, _, _ = variants.render(tmp_path, hook, [0.5 * i for i in range(40)], "punch", "100% vibe, reducere 50 %")
    assert path.exists() and path.stat().st_size > 0


def test_upload_rejected_by_content_length():
    """Fix 6: refuse before spooling the body."""
    r = client.post("/api/tracks/demo/video", content=b"x", headers={"content-length": str(130 * 1024 * 1024),
                                                                      "content-type": "multipart/form-data; boundary=x"})
    assert r.status_code == 413 and r.json()["error"]["code"] == "TOO_LARGE"


@pytest.mark.parametrize("seg", [{"segment_id": ["v1"], "start_sec": 1, "end_sec": 8},
                                 {"segment_id": "v1", "start_sec": 10 ** 400, "end_sec": 8},
                                 {"segment_id": 7, "start_sec": 1, "end_sec": 8}])
def test_bad_segment_types_are_400(tmp_data, seg):
    """Fix 10."""
    r = client.put("/api/tracks/demo/video/segments", json={"segments": [seg]})
    assert r.status_code == 400 and r.json()["error"]["code"] == "BAD_VIDEO", r.text


@pytest.mark.parametrize("name,status", [("track.json", 404), ("results.json", 404), ("video.json", 404),
                                         ("audio.mp3", 200)])
def test_media_serves_only_media_files(name, status):
    """Fix 11 (real data/demo, installed at startup)."""
    assert client.get(f"/media/demo/{name}").status_code == status


def test_freeze_strips_query_and_model(tmp_path):
    """Carry-over: freeze copes with ?v= URLs from a caption edit and drops rescore state."""
    from app import freeze
    data, dst = tmp_path / "data", tmp_path / "cache"
    src = data / "t_0a0b0c"
    shutil.copytree(REAL_CACHE, src)
    import json
    r = json.loads((src / "results.json").read_text(encoding="utf-8"))
    r["model"] = {"kind": "adapted"}
    r["model_params"] = {}
    for v in r["variants"]:
        for k in ("video_url", "thumb_url"):
            v[k] = v[k].replace("/media/demo/", "/media/t_0a0b0c/") + "?v=123"
        v["score_default"] = 1
    (src / "results.json").write_text(json.dumps(r), encoding="utf-8")
    t = json.loads((src / "track.json").read_text(encoding="utf-8"))
    t["track_id"] = "t_0a0b0c"
    (src / "track.json").write_text(json.dumps(t).replace("/media/demo/", "/media/t_0a0b0c/"), encoding="utf-8")
    freeze.freeze("t_0a0b0c", data=data, dst=dst)
    out = json.loads((dst / "results.json").read_text(encoding="utf-8"))
    assert "model" not in out and "model_params" not in out
    assert all("?" not in v["video_url"] and "score_default" not in v for v in out["variants"])


def test_413_carries_cors_headers():
    """Final gate: the browser must be able to read the size error (CORS outermost)."""
    r = client.post("/api/tracks/demo/video", content=b"x",
                    headers={"content-length": str(130 * 1024 * 1024), "origin": "http://localhost:3000",
                             "content-type": "multipart/form-data; boundary=x"})
    assert r.status_code == 413 and r.headers.get("access-control-allow-origin") == "http://localhost:3000"
