"""Jobs, variants/results routes and the demo freeze, against the contract.

variants/scoring/captions are replaced by fakes (no ffmpeg, no network), so this tests the job
machinery and the routes, not the renders. All data lives in a temp dir (store.DATA/CACHE patched).
"""
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import freeze, jobs, store
from app.main import app
from tests.test_hooks import make_song

client = TestClient(app)
LENGTH = {"lyric": 15.0, "punch": 9.0, "pov": 12.0}
CUTS = {"lyric": 4, "punch": 9, "pov": 7}


def fake_render(track_dir, hook, beats, style, caption, seed=0):
    out = Path(track_dir) / f"{hook['hook_id']}-{style}.mp4"
    out.write_bytes(b"mp4")
    out.with_suffix(".jpg").write_bytes(b"jpg")
    return out, CUTS[style], LENGTH[style]


def fake_score(hook, n_cuts, length, caption, hook_offset=0.0, *, caption_points=None, **_v2):
    b = {"hook": round(0.3 * hook["score"]), "length": 25 if length <= 12 else 20,
         "cut_density": min(25, n_cuts * 3), "caption": 20 if caption_points is None else caption_points}
    return sum(b.values()), b, "Puncte forte: hook și ritm."


def fake_explain(winner, others):
    return f"Varianta {winner['variant_id']} a câștigat."


def fake_make(track, hook_ids):
    return [{"hook_id": h, "style": s, "caption": f"text {h} {s}", "post_text": "Pune-o pe repeat.",
             "hashtags": ["#fyp", "a", "b", "c", "d", "e"]} for h in hook_ids for s in LENGTH]


def pipeline(render=fake_render, make=fake_make):
    return lambda: (SimpleNamespace(render=render),
                    SimpleNamespace(score=fake_score, explain=fake_explain),
                    SimpleNamespace(make=make))


@pytest.fixture(scope="module")
def tmp_store(tmp_path_factory):
    mp = pytest.MonkeyPatch()
    root = tmp_path_factory.mktemp("store")
    mp.setattr(store, "DATA", root / "data")
    mp.setattr(store, "CACHE", root / "cache" / "demo")
    store.DATA.mkdir()
    yield root
    mp.undo()


@pytest.fixture(scope="module")
def track(tmp_store, tmp_path_factory):
    wav = make_song(tmp_path_factory.mktemp("audio") / "song.wav")
    with open(wav, "rb") as f:
        r = client.post("/api/tracks", files={"file": ("song.wav", f, "audio/wav")}, data={"title": "Test"})
    assert r.status_code == 200, r.text
    assert (store.DATA / r.json()["track_id"]).exists()  # written to the temp store
    return r.json()


@pytest.fixture(autouse=True)
def fakes(monkeypatch):
    monkeypatch.setattr(jobs, "_pipeline", pipeline())


def assert_error_shape(r, status, code):
    assert r.status_code == status, r.text
    body = r.json()
    assert set(body) == {"error"} and set(body["error"]) == {"code", "message"}
    assert body["error"]["code"] == code and body["error"]["message"]


def wait(jid, timeout=10):
    t0 = time.time()
    while time.time() - t0 < timeout:
        j = client.get(f"/api/jobs/{jid}").json()
        if j["status"] in ("done", "failed"):
            return j
        time.sleep(0.05)
    raise AssertionError(f"job {jid} never finished")


def run(tid, body=None):
    r = client.post(f"/api/tracks/{tid}/variants", json=body)
    assert r.status_code == 202, r.text
    return wait(r.json()["job_id"])


V2_OPTIONAL = {"caption_analysis", "score_default", "video_segment_id"}  # CONTRACT.md "v2 additions"


def check_variant(v, tid):
    assert set(v) - V2_OPTIONAL == {"variant_id", "hook_id", "style", "video_url", "thumb_url", "duration_sec",
                                    "caption", "post_text", "hashtags", "score", "score_breakdown", "reason"}
    assert "facts" not in v  # internal, stripped by store.with_urls
    assert v["variant_id"] == f"{v['hook_id']}-{v['style']}" and v["style"] in LENGTH
    assert v["video_url"] == f"{store.BASE}/media/{tid}/{v['variant_id']}.mp4"
    assert v["thumb_url"] == f"{store.BASE}/media/{tid}/{v['variant_id']}.jpg"
    assert v["score"] == sum(v["score_breakdown"].values())
    assert set(v["score_breakdown"]) == {"hook", "length", "cut_density", "caption"}
    assert len(v["hashtags"]) <= 5 and not any(h.startswith("#") for h in v["hashtags"])


def check_results(r, tid, n):
    assert set(r) == {"track_id", "winner_variant_id", "variants", "summary", "explanation"}
    assert r["track_id"] == tid and len(r["variants"]) == n
    scores = [v["score"] for v in r["variants"]]
    assert scores == sorted(scores, reverse=True)
    assert r["winner_variant_id"] == r["variants"][0]["variant_id"]
    for v in r["variants"]:
        check_variant(v, tid)
    s = r["summary"]
    assert s["variants_generated"] == n and s["best_score"] == scores[0]
    assert s["avg_score"] == round(sum(scores) / n)
    assert s["manual_hours_saved"] == round(n * 40 / 60, 1) and s["generation_sec"] >= 0
    assert r["explanation"]


def test_full_flow(track):
    tid = track["track_id"]
    r = client.post(f"/api/tracks/{tid}/variants", json={})
    assert r.status_code == 202
    j = r.json()
    assert set(j) == {"job_id", "track_id", "status", "progress", "done", "total", "variants", "error"}
    assert j["track_id"] == tid and j["total"] == 9 and j["status"] in ("queued", "running", "done")
    j = wait(j["job_id"])
    assert j["status"] == "done" and j["error"] is None
    assert j["done"] == j["total"] == 9 and j["progress"] == 1.0 and len(j["variants"]) == 9
    for v in j["variants"]:
        check_variant(v, tid)
    r = client.get(f"/api/tracks/{tid}/results")
    assert r.status_code == 200
    check_results(r.json(), tid, 9)


def test_no_body_and_subset(track):
    tid = track["track_id"]
    r = client.post(f"/api/tracks/{tid}/variants")  # no body at all -> all hooks
    assert r.status_code == 202 and r.json()["total"] == 9
    wait(r.json()["job_id"])
    j = run(tid, {"hook_ids": ["h2", "h2"]})  # duplicates collapse
    assert j["status"] == "done" and j["total"] == 3
    assert {v["hook_id"] for v in j["variants"]} == {"h2"}


def test_job_failure(track, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("ffmpeg a căzut")
    monkeypatch.setattr(jobs, "_pipeline", pipeline(render=boom))
    tid = track["track_id"]
    j = run(tid)
    assert j["status"] == "failed" and j["error"].startswith("PIPELINE_FAILED:")
    assert_error_shape(client.get(f"/api/tracks/{tid}/results"), 409, "NOT_READY")


def test_captions_failure_fails_job(track, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("captions")
    monkeypatch.setattr(jobs, "_pipeline", pipeline(make=boom))
    j = run(track["track_id"])
    assert j["status"] == "failed" and j["error"].startswith("PIPELINE_FAILED:")


def test_partial_failure_keeps_good_variants(track, monkeypatch):
    def flaky(track_dir, hook, beats, style, caption, seed=0):
        if style == "pov":
            raise RuntimeError("pov broken")
        return fake_render(track_dir, hook, beats, style, caption, seed)
    monkeypatch.setattr(jobs, "_pipeline", pipeline(render=flaky))
    tid = track["track_id"]
    j = run(tid)
    assert j["status"] == "done" and j["error"] is None
    assert j["done"] == j["total"] == 6 and j["progress"] == 1.0
    check_results(client.get(f"/api/tracks/{tid}/results").json(), tid, 6)


def test_second_post_returns_running_job_and_hides_old_results(track, monkeypatch):
    tid = track["track_id"]
    run(tid)  # leave fresh results on disk
    assert client.get(f"/api/tracks/{tid}/results").status_code == 200
    gate = threading.Event()

    def slow(*a, **k):
        assert gate.wait(10)
        return fake_render(*a, **k)
    monkeypatch.setattr(jobs, "_pipeline", pipeline(render=slow))
    j1 = client.post(f"/api/tracks/{tid}/variants", json={}).json()
    j2 = client.post(f"/api/tracks/{tid}/variants", json={}).json()
    assert j1["job_id"] == j2["job_id"]
    assert_error_shape(client.get(f"/api/tracks/{tid}/results"), 409, "NOT_READY")
    gate.set()
    assert wait(j1["job_id"])["status"] == "done"
    assert client.get(f"/api/tracks/{tid}/results").status_code == 200


def test_errors_use_contract_shape(track):
    tid = track["track_id"]
    assert_error_shape(client.post("/api/tracks/t_000000/variants", json={}), 404, "NOT_FOUND")
    assert_error_shape(client.post("/api/tracks/../variants", json={}), 404, "NOT_FOUND")
    assert_error_shape(client.get("/api/tracks/t_000000/results"), 404, "NOT_FOUND")
    assert_error_shape(client.get("/api/jobs/j_nope"), 404, "NOT_FOUND")
    assert_error_shape(client.post(f"/api/tracks/{tid}/variants", json={"hook_ids": ["h9"]}), 404, "NOT_FOUND")
    for bad in ([1, 2], {"hook_ids": "h1"}, {"hook_ids": [1]}):
        assert_error_shape(client.post(f"/api/tracks/{tid}/variants", json=bad), 400, "BAD_AUDIO")
    r = client.post(f"/api/tracks/{tid}/variants", content=b"{not json",
                    headers={"Content-Type": "application/json"})
    assert_error_shape(r, 400, "BAD_AUDIO")
    assert not jobs.running(tid)  # none of these started a job


def test_results_409_before_any_job(tmp_store, tmp_path):
    tid = "t_abcdef"
    store.save(tid, "track.json", {"track_id": tid, "hooks": []})
    assert_error_shape(client.get(f"/api/tracks/{tid}/results"), 409, "NOT_READY")


def test_freeze_and_demo_job(track):
    tid = track["track_id"]
    # no demo in the cache yet: clean errors, no crash
    assert_error_shape(client.post("/api/tracks/demo/variants", json={}), 404, "NOT_FOUND")
    run(tid)
    mb = freeze.freeze(tid)
    cache = store.CACHE
    names = {p.name for p in cache.iterdir()}
    assert {"track.json", "results.json", "audio.mp3"} <= names
    assert "track.wav" not in names and not any(n.startswith("upload") for n in names)
    assert len([n for n in names if n.endswith(".mp4")]) == 9 and mb < freeze.LIMIT_MB
    assert tid not in (cache / "results.json").read_text() + (cache / "track.json").read_text()

    t = client.get("/api/tracks/demo").json()
    assert t["track_id"] == "demo" and t["audio_url"] == f"{store.BASE}/media/demo/audio.mp3"
    r = client.post("/api/tracks/demo/variants", json={})
    assert r.status_code == 202
    j = r.json()
    assert j["status"] == "done" and j["done"] == j["total"] == 9 and j["progress"] == 1.0
    for v in j["variants"]:
        check_variant(v, "demo")
    assert client.get(f"/api/jobs/{j['job_id']}").json()["status"] == "done"
    check_results(client.get("/api/tracks/demo/results").json(), "demo", 9)

    # demo track present but results missing from the cache: contract error, not a crash
    # (a demo generate restores data/demo from the cache, so remove it from both; store.CACHE is a tmp dir here)
    (store.DATA / "demo" / "results.json").unlink()
    (store.CACHE / "results.json").unlink()
    assert_error_shape(client.post("/api/tracks/demo/variants", json={}), 409, "NOT_READY")


def test_freeze_refuses_unfinished_track(tmp_store):
    store.save("t_fedcba", "track.json", {"track_id": "t_fedcba"})
    with pytest.raises(SystemExit):
        freeze.freeze("t_fedcba")
    with pytest.raises(SystemExit):
        freeze.freeze("../etc")
