"""v2 user video: analysis, segments, upload and segment routes, rendering with footage, demo video.

Synthetic clips are made with ffmpeg lavfi in temp dirs (never committed, never in assets/).
"""
import hashlib
import json
import shutil
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import captions as captions_mod, jobs, store, variants, videos
from app.main import app

client = TestClient(app)
REAL_CACHE = store.CACHE


def ff(*args):
    subprocess.run(["ffmpeg", "-y", "-nostdin", "-loglevel", "error", *args], check=True)


def make_video(path, parts=(("testsrc2", 8), ("color=c=gray", 6), ("mandelbrot", 8), ("color=c=navy", 6)),
               size="180x320", audio=False):
    """Concatenate lavfi sources: moving parts and static parts, so segments have something to pick."""
    args, graph = [], ""
    for i, (src, d) in enumerate(parts):
        args += ["-f", "lavfi", "-t", str(d), "-i", f"{src}{':' if '=' in src else '='}s={size}:r=15"]
        graph += f"[{i}:v]format=yuv420p,setsar=1[v{i}];"
    graph += "".join(f"[v{i}]" for i in range(len(parts))) + f"concat=n={len(parts)}:v=1:a=0[o]"
    extra = ["-f", "lavfi", "-i", "sine=f=440:d=5"] if audio else []
    ff(*args, *extra, "-filter_complex", graph, "-map", "[o]", *(["-map", f"{len(parts)}:a"] if audio else []),
       "-c:v", "libx264", "-preset", "ultrafast", "-shortest" if audio else "-an", str(path))
    return path


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                       capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def tree_hash(d):
    h = hashlib.sha256()
    for f in sorted(Path(d).iterdir()):
        h.update(f.name.encode() + f.read_bytes())
    return h.hexdigest()


def assert_error(r, status, code):
    assert r.status_code == status, r.text
    body = r.json()
    assert set(body) == {"error"} and body["error"]["code"] == code and body["error"]["message"]


def check_segments(segs, duration):
    assert [s["segment_id"] for s in segs] == ["v1", "v2", "v3"]
    for s in segs:
        assert 5 - 0.01 <= s["end_sec"] - s["start_sec"] <= 15 + 0.01
        assert 0 <= s["start_sec"] and s["end_sec"] <= duration + 0.01
        assert set(s["breakdown"]) == {"motion", "change", "quality", "opening"}
        assert s["score"] == sum(s["breakdown"].values()) and 0 <= s["score"] <= 100
        for k, m in videos.MAX.items():
            assert 0 <= s["breakdown"][k] <= m
        assert s["label"] and s["reason"]


@pytest.fixture(scope="module")
def clip(tmp_path_factory):
    return make_video(tmp_path_factory.mktemp("vid") / "clip.mp4")


@pytest.fixture(scope="module")
def analysed(clip, tmp_path_factory):
    out = tmp_path_factory.mktemp("analysed")
    t0 = time.time()
    feats = videos.analyze_video(clip, out)
    return out, feats, time.time() - t0


@pytest.fixture(scope="module")
def tmp_store(tmp_path_factory):
    """A temp DATA folder with a copy of the real demo; the real cache/demo is only read."""
    mp = pytest.MonkeyPatch()
    root = tmp_path_factory.mktemp("store")
    mp.setattr(store, "DATA", root / "data")
    store.DATA.mkdir()
    shutil.copytree(REAL_CACHE, store.DATA / "demo")
    yield root
    mp.undo()


# --- analysis and segments -------------------------------------------------------------------------
def test_analyze_outputs(analysed):
    out, f, sec = analysed
    assert sec < 15
    assert abs(f["duration_sec"] - 28) < 0.5
    assert len(f["activity"]) == 400 and all(0 <= v <= 1 for v in f["activity"])
    assert len(f["motion"]) == len(f["cuts"]) == len(f["sharpness"]) == len(f["brightness"]) == 28
    assert (out / f["proxy"]).is_file() and (out / f["filmstrip"]).is_file() and (out / "video.json").is_file()
    assert not list(out.glob(".tmp-*"))
    v = [s for s in probe(out / f["proxy"])["streams"] if s["codec_type"] == "video"][0]
    assert (v["width"], v["height"]) == (720, 1280) and v["codec_name"] == "h264"
    strip = probe(out / f["filmstrip"])["streams"][0]
    assert strip["height"] == videos.FILMSTRIP_H and f["filmstrip_frames"] == videos.FILMSTRIP_FRAMES
    assert sum(f["cuts"]) >= 2  # the joins between moving and static parts


def test_pick_segments(analysed):
    _, f, _ = analysed
    v = videos.track_video("t_abc123", f)
    assert v["video_url"] == f"/media/t_abc123/{f['proxy']}"
    segs = v["segments"]
    check_segments(segs, f["duration_sec"])
    assert segs[0]["score"] >= segs[1]["score"] >= segs[2]["score"]
    # the static parts (8-14 s gray, 22-28 s navy) should not be the best window
    assert not (8 <= segs[0]["start_sec"] and segs[0]["end_sec"] <= 14)


@pytest.mark.parametrize("duration", [5.0, 5.6, 9.0, 12.0, 16.0, 45.0, 180.0])
def test_pick_segments_always_three(duration):
    n = int(duration + 0.999)
    f = {"motion": [0.01 * (i % 7) for i in range(n)], "cuts": [i % 5 == 0 for i in range(n)],
         "sharpness": [500.0] * n, "brightness": [0.5] * n, "motion_norm": 0.05}
    check_segments(videos.pick_segments(f, duration), duration)


def test_score_segment_bounds(analysed):
    _, f, _ = analysed
    d = f["duration_sec"]
    for a, b in [(0, 5), (0, 15), (d - 5, d), (d - 15, d), (3.3, 9.7), (-1, 4), (d - 2, d + 3)]:
        s = videos.score_segment(f, a, b)
        assert s["score"] == sum(s["breakdown"].values()) and 0 <= s["score"] <= 100
    moving = videos.score_segment(f, 0, 8)
    static = videos.score_segment(f, 8.5, 13.5)
    assert moving["breakdown"]["motion"] > static["breakdown"]["motion"]
    zero = {"motion": [0.0] * 10, "cuts": [0] * 10, "sharpness": [1.0] * 10, "brightness": [0.0] * 10}
    s = videos.score_segment(zero, 0, 10)
    assert s["score"] == 0 and s["label"] == "Segment calm"


def test_bad_videos(tmp_path):
    (tmp_path / "junk.mp4").write_bytes(b"not a video at all" * 100)
    with pytest.raises(videos.BadVideo):
        videos.analyze_video(tmp_path / "junk.mp4", tmp_path)
    short = make_video(tmp_path / "short.mp4", parts=(("testsrc2", 3),))
    with pytest.raises(videos.BadVideo, match="scurt"):
        videos.analyze_video(short, tmp_path)
    ff("-f", "lavfi", "-i", "sine=f=440:d=8", str(tmp_path / "audio.m4a"))
    with pytest.raises(videos.BadVideo, match="pistă video"):
        videos.analyze_video(tmp_path / "audio.m4a", tmp_path)
    assert not list(tmp_path.glob("video-*")) and not list(tmp_path.glob(".tmp-*"))


# --- routes ----------------------------------------------------------------------------------------
def upload(tid, path, rights="1", name=None, ctype="video/mp4"):
    with open(path, "rb") as fh:
        return client.post(f"/api/tracks/{tid}/video", files={"file": (name or Path(path).name, fh, ctype)},
                           data={"rights": rights} if rights is not None else {})


@pytest.fixture(scope="module")
def uploaded(tmp_store, clip):
    store.save("t_abc123", "track.json", {"track_id": "t_abc123", "title": "T", "hooks": []})
    r = upload("t_abc123", clip)
    assert r.status_code == 200, r.text
    return r.json()


def test_upload_errors(tmp_store, clip, tmp_path):
    store.save("t_bad001", "track.json", {"track_id": "t_bad001", "hooks": []})
    assert_error(upload("t_bad001", clip, rights=None), 400, "BAD_VIDEO")
    assert_error(upload("t_bad001", clip, rights="0"), 400, "BAD_VIDEO")
    assert "drepturile" in upload("t_bad001", clip, rights=None).json()["error"]["message"]
    junk = tmp_path / "junk.mp4"
    junk.write_bytes(b"\x00garbage" * 5000)
    assert_error(upload("t_bad001", junk), 400, "BAD_VIDEO")
    assert_error(upload("t_bad001", junk, name="notes.txt", ctype="text/plain"), 400, "BAD_VIDEO")
    assert_error(upload("t_ffffff", clip), 404, "NOT_FOUND")
    assert_error(client.post("/api/tracks/t_bad001/video", data={"rights": "1"}), 400, "BAD_VIDEO")
    d = store.DATA / "t_bad001"
    assert sorted(p.name for p in d.iterdir()) == ["track.json"]  # partial files cleaned up
    assert "video" not in store.load("t_bad001", "track.json")


def test_upload_too_large(tmp_store, clip, monkeypatch):
    import app.main as main
    monkeypatch.setattr(main, "MAX_VIDEO", 1000)
    store.save("t_b16001", "track.json", {"track_id": "t_b16001", "hooks": []})
    assert_error(upload("t_b16001", clip), 413, "TOO_LARGE")
    assert sorted(p.name for p in (store.DATA / "t_b16001").iterdir()) == ["track.json"]


def test_upload_while_job_running(tmp_store, clip, monkeypatch):
    store.save("t_a00001", "track.json", {"track_id": "t_a00001", "hooks": []})
    monkeypatch.setitem(jobs.ACTIVE, "t_a00001", "j_x")
    assert_error(upload("t_a00001", clip), 409, "NOT_READY")


def test_upload_ok(uploaded):
    v = uploaded["video"]
    assert v["video_url"].startswith(f"{store.BASE}/media/t_abc123/video-")
    assert v["filmstrip_url"].startswith(f"{store.BASE}/media/t_abc123/filmstrip-")
    assert len(v["activity"]) == 400 and v["filmstrip_frames"] == 20
    check_segments(v["segments"], v["duration_sec"])
    assert client.get("/api/tracks/t_abc123").json()["video"] == v
    assert (store.DATA / "t_abc123" / v["video_url"].rsplit("/", 1)[-1]).is_file()
    names = {p.name for p in (store.DATA / "t_abc123").iterdir()}
    assert not any(n.startswith(".") for n in names)  # raw upload and temp files are gone


def test_reupload_replaces_files(tmp_store, clip):
    store.save("t_e00001", "track.json", {"track_id": "t_e00001", "hooks": []})
    first = upload("t_e00001", clip).json()["video"]
    second = upload("t_e00001", clip, name="clip.MOV", ctype="video/quicktime").json()["video"]
    assert first["video_url"] != second["video_url"]
    assert len(list((store.DATA / "t_e00001").glob("video-*.mp4"))) == 1


def put(tid, body):
    return client.put(f"/api/tracks/{tid}/video/segments", json=body)


def test_put_segments(uploaded):
    t0 = time.time()
    r = put("t_abc123", {"segments": [{"segment_id": "v3", "start_sec": 0.0, "end_sec": 8.0}]})
    assert r.status_code == 200, r.text
    assert time.time() - t0 < 1.0
    segs = r.json()["video"]["segments"]
    check_segments(segs, r.json()["video"]["duration_sec"])
    assert (segs[2]["start_sec"], segs[2]["end_sec"]) == (0.0, 8.0)
    before = {s["segment_id"]: s for s in uploaded["video"]["segments"]}
    assert segs[0] == before["v1"] and segs[1] == before["v2"]  # untouched ones keep their values
    # put the edited v3 on a static part: it gets a low score, but the order stays v1, v2, v3
    r = put("t_abc123", {"segments": [{"segment_id": "v1", "start_sec": 8.5, "end_sec": 13.5},
                                      {"segment_id": "v2", "start_sec": 13, "end_sec": 28}]})
    segs = r.json()["video"]["segments"]
    check_segments(segs, 28)
    assert segs[0]["start_sec"] == 8.5 and segs[1]["end_sec"] == 28
    assert segs[0]["score"] < segs[2]["score"]  # worse than v3 now, still first: never re-sorted
    assert client.get("/api/tracks/t_abc123").json()["video"]["segments"] == segs


@pytest.mark.parametrize("body", [
    None, [], {}, {"segments": []}, {"segments": "v1"},
    {"segments": [{"segment_id": "v4", "start_sec": 0, "end_sec": 8}]},
    {"segments": [{"segment_id": "v1", "start_sec": 0, "end_sec": 4}]},            # too short
    {"segments": [{"segment_id": "v1", "start_sec": 0, "end_sec": 16}]},           # too long
    {"segments": [{"segment_id": "v1", "start_sec": 25, "end_sec": 31}]},          # past the end
    {"segments": [{"segment_id": "v1", "start_sec": -1, "end_sec": 6}]},
    {"segments": [{"segment_id": "v1", "start_sec": "0", "end_sec": 6}]},
    {"segments": [{"segment_id": "v1", "start_sec": True, "end_sec": 6}]},
    {"segments": [{"segment_id": "v1", "start_sec": 0, "end_sec": 6}] * 2},        # repeated id
    {"segments": [{"segment_id": f"v{i}", "start_sec": 0, "end_sec": 6} for i in (1, 2, 3, 1)]},
])
def test_put_segments_invalid(uploaded, body):
    before = store.load("t_abc123", "track.json")
    assert_error(put("t_abc123", body), 400, "BAD_VIDEO")
    assert store.load("t_abc123", "track.json") == before


def test_put_segments_not_ready(tmp_store):
    store.save("t_c00001", "track.json", {"track_id": "t_c00001", "hooks": []})
    body = {"segments": [{"segment_id": "v1", "start_sec": 0, "end_sec": 8}]}
    assert_error(put("t_c00001", body), 409, "NOT_READY")
    assert_error(put("t_ffffff", body), 404, "NOT_FOUND")
    r = client.put("/api/tracks/t_abc123/video/segments", content=b"{nope")
    assert_error(r, 400, "BAD_VIDEO")


# --- demo -------------------------------------------------------------------------------------------
def test_demo_track_has_video(tmp_store):
    t = client.get("/api/tracks/demo").json()
    v = t["video"]
    assert v["video_url"].startswith(f"{store.BASE}/media/demo/video-")
    assert len(v["activity"]) == 400 and all(0 <= x <= 1 for x in v["activity"])
    check_segments(v["segments"], v["duration_sec"])
    assert 15 <= v["duration_sec"] <= 20   # 18 s of the approved concert clip (scripts/make_concert_demo.py)
    for k in ("video_url", "filmstrip_url"):
        name = v[k].rsplit("/", 1)[-1]
        assert (REAL_CACHE / name).is_file()
    assert (REAL_CACHE / "video.json").is_file()
    size = sum(f.stat().st_size for f in REAL_CACHE.iterdir()) / 1024 / 1024
    assert size < 40


def test_demo_upload_and_edit_never_touch_cache(tmp_store, clip):
    h = tree_hash(REAL_CACHE)
    seg = client.get("/api/tracks/demo").json()["video"]["segments"][1]
    r = put("demo", {"segments": [{"segment_id": "v2", "start_sec": seg["start_sec"] + 1,
                                   "end_sec": seg["start_sec"] + 7}]})
    assert r.status_code == 200, r.text
    assert [s["segment_id"] for s in r.json()["video"]["segments"]] == ["v1", "v2", "v3"]
    # demo is shared by every visitor: the re-score is answered but never saved
    assert client.get("/api/tracks/demo").json()["video"]["segments"][1]["start_sec"] == seg["start_sec"]
    r = upload("demo", clip)   # demo's video is fixed
    assert r.status_code == 400 and r.json()["error"]["code"] == "BAD_VIDEO", r.text
    assert tree_hash(REAL_CACHE) == h


# --- rendering with footage ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def song_dir(tmp_path_factory):
    d = tmp_path_factory.mktemp("song")
    ff("-f", "lavfi", "-i", "sine=f=220:d=40", "-ac", "1", "-ar", "22050", str(d / "track.wav"))
    return d


@pytest.mark.parametrize("seg", [(3.0, 8.0), (10.0, 25.0), (23.0, 28.0)])
@pytest.mark.parametrize("style", ["punch", "lyric"])
def test_render_with_footage(analysed, song_dir, monkeypatch, seg, style):
    monkeypatch.setattr(variants, "BROLL", [])  # footage never needs b-roll
    out_dir, f, _ = analysed
    beats = [round(0.5 * i, 3) for i in range(80)]
    hook = {"hook_id": "h1", "start_sec": 4.0}
    path, n_cuts, length = variants.render(song_dir, hook, beats, style, "test ăîșț", footage=(
        str(out_dir / f["proxy"]), *seg))
    assert abs(length - (seg[1] - seg[0])) < 0.05 and n_cuts >= 1
    info = probe(path)
    v = [s for s in info["streams"] if s["codec_type"] == "video"][0]
    assert (v["width"], v["height"]) == (720, 1280)
    assert [s for s in info["streams"] if s["codec_type"] == "audio"]
    assert abs(float(info["format"]["duration"]) - length) < 0.15
    assert abs(int(v["nb_frames"]) - round(length * variants.FPS)) <= 2


def test_footage_starts_stay_inside():
    import random
    pts = [0.0, 0.5, 1.0, 1.5, 3.0, 5.0, 7.5, 9.0]
    starts = variants._footage_starts(random.Random(1), 10.0, 19.0, pts)
    assert starts[0] == 10.0 and len(starts) == len(pts) - 1
    for s, a, b in zip(starts, pts, pts[1:]):
        assert 10.0 <= s and s + (b - a) <= 19.0 + 1e-9
    assert len(set(starts)) > 1


# --- job pairing ------------------------------------------------------------------------------------------
def test_job_pairs_segments_with_hooks(tmp_store, uploaded, monkeypatch):
    calls = []

    def fake_render(track_dir, hook, beats, style, caption, seed=0, footage=None):
        calls.append((hook["hook_id"], footage))
        out = Path(track_dir) / f"{hook['hook_id']}-{style}.mp4"
        out.write_bytes(b"mp4")
        out.with_suffix(".jpg").write_bytes(b"jpg")
        return out, 5, (footage[2] - footage[1]) if footage else 9.0

    def fake_score(hook, n_cuts, length, caption, hook_offset=0.0, video_score=None, **_v2):
        b = {"hook": 10 + (video_score or 0) // 10, "length": 20, "cut_density": 20, "caption": 10}
        return sum(b.values()), b, "ok"

    make = lambda track, ids: [{"hook_id": h, "style": s, "caption": "c", "post_text": "p", "hashtags": []}
                               for h in ids for s in jobs.STYLES]
    monkeypatch.setattr(jobs, "_pipeline", lambda: (SimpleNamespace(render=fake_render),
                                                    SimpleNamespace(score=fake_score, explain=lambda w, o: "x"),
                                                    SimpleNamespace(make=make,
                                                                    score_captions=captions_mod.score_captions)))
    t = store.load("t_abc123", "track.json")
    t.update(hooks=[{"hook_id": f"h{i}", "start_sec": 0, "end_sec": 10, "score": 80} for i in (1, 2, 3)], beats=[])
    store.save("t_abc123", "track.json", t)
    jid = jobs.start(t, ["h1", "h2", "h3"])["job_id"]
    for _ in range(200):
        if jobs.get(jid)["status"] in ("done", "failed"):
            break
        time.sleep(0.02)
    assert jobs.get(jid)["status"] == "done"
    segs = {s["segment_id"]: s for s in t["video"]["segments"]}
    for hid, foot in calls:
        sid = "v" + hid[1]
        assert foot[1:] == (segs[sid]["start_sec"], segs[sid]["end_sec"]) and Path(foot[0]).is_file()
    raw = store.load("t_abc123", "results.json")["variants"]
    for v in raw:
        sid = "v" + v["hook_id"][1]
        assert v["video_segment_id"] == sid and v["facts"]["video_score"] == segs[sid]["score"]
        assert v["score"] == sum(v["score_breakdown"].values())


def test_freeze_copies_video(tmp_store, uploaded, tmp_path):
    """Runs after the pairing test (results.json exists): freeze keeps the video files and video.json."""
    from app import freeze
    (store.DATA / "t_abc123" / "audio.mp3").write_bytes(b"mp3")
    dst = tmp_path / "cache"
    freeze.freeze("t_abc123", dst=dst)
    t = json.loads((dst / "track.json").read_text(encoding="utf-8"))
    for k in ("video_url", "filmstrip_url"):
        assert t["video"][k].startswith("/media/demo/") and (dst / t["video"][k].rsplit("/", 1)[-1]).is_file()
    assert (dst / "video.json").is_file()
    assert tree_hash(REAL_CACHE) != tree_hash(dst)  # wrote to the temp dst, never the real cache
