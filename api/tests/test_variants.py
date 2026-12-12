"""Rendering with ffmpeg on synthetic b-roll and a synthetic song (test fixtures only, in tmp dirs;
never copied into assets/broll).

Set HOOKLAB_BENCH=1 to also time 9 variants sequentially vs ThreadPoolExecutor(3) (Checkpoint 1).
"""
import json
import os
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from app import hooks, variants
from tests.test_hooks import make_song

RO_CAPTION = "când refrenul ăsta intră la 2 noaptea: șî țâță „ok”"


def ffprobe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                       capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def make_clip(path, src, size, dur):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"{src}{'' if src.endswith(':') else '='}s={size}:r=30:d={dur}",
                    "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", str(path)], check=True)
    return path


@pytest.fixture(scope="module")
def broll(tmp_path_factory):
    d = tmp_path_factory.mktemp("broll")
    return [
        make_clip(d / "portrait.mp4", "testsrc2", "720x1280", 10),
        make_clip(d / "landscape.mp4", "testsrc2", "1920x1080", 6),
        make_clip(d / "short.mp4", "color=c=teal:", "1080x1920", 3),
        make_clip(d / "tiny.mp4", "testsrc2", "640x480", 1),     # shorter than most segments: must loop
    ]


@pytest.fixture(scope="module")
def track(tmp_path_factory):
    d = tmp_path_factory.mktemp("track")
    make_song(d / "track.wav")
    t = hooks.analyze(d / "track.wav", "t_test", "Test")
    return d, t


@pytest.fixture(autouse=True)
def patched_broll(monkeypatch, broll):
    monkeypatch.setattr(variants, "BROLL", broll)


def check_video(out, length):
    info = ffprobe(out)
    v = [s for s in info["streams"] if s["codec_type"] == "video"]
    a = [s for s in info["streams"] if s["codec_type"] == "audio"]
    assert len(v) == 1 and len(a) == 1
    assert (v[0]["width"], v[0]["height"]) == (720, 1280)
    assert v[0]["codec_name"] == "h264" and v[0]["pix_fmt"] == "yuv420p"
    assert a[0]["codec_name"] == "aac"
    assert abs(float(info["format"]["duration"]) - length) <= 0.3
    assert abs(float(v[0]["duration"]) - length) <= 0.3          # video covers the whole clip
    thumb = ffprobe(out.with_suffix(".jpg"))["streams"][0]
    assert (thumb["width"], thumb["height"]) == (360, 640)


def test_paths_anchored_to_api_folder():
    assert variants.ROOT.name == "api" and os.path.isfile(variants.FONT)


def test_no_broll_is_a_clear_error(monkeypatch, track):
    monkeypatch.setattr(variants, "BROLL", [])
    d, t = track
    with pytest.raises(RuntimeError, match="b-roll"):
        variants.render(d, t["hooks"][0], t["beats"], "punch", "x")


@pytest.mark.parametrize("style", list(variants.STYLES))
def test_cut_points_without_beats(style):
    cfg = variants.STYLES[style]
    for beats in ([], [100.0], [0.0, 0.5]):              # none, one, outside the window
        pts = variants.cut_points(beats, 50.0, cfg["length"], cfg["every"])
        assert pts[0] == 0 and pts[-1] == cfg["length"] and len(pts) >= 3
        assert all(b - a >= variants.MIN_SEG for a, b in zip(pts, pts[1:]))


def test_cut_points_follow_beats():
    beats = [i * 0.5 for i in range(400)]                 # 120 BPM
    pts = variants.cut_points(beats, 10.0, 9.0, variants.STYLES["punch"]["every"])
    assert pts[:5] == [0.0, 0.5, 1.0, 1.5, 2.0]           # first 4 cuts on every beat, then every 2
    assert pts[5] == 3.0 and pts[-1] == 9.0


@pytest.mark.parametrize("style", list(variants.STYLES))
def test_render_style(track, style):
    d, t = track
    out, n_cuts, length = variants.render(d, t["hooks"][0], t["beats"], style, RO_CAPTION)
    assert out == d / f"h1-{style}.mp4" and out.with_suffix(".jpg").exists()
    assert length == variants.STYLES[style]["length"] and n_cuts >= 2
    check_video(out, length)
    head = out.read_bytes()[:200_000]
    assert head.find(b"moov") < head.find(b"mdat")        # +faststart


def test_hook_near_end_gives_valid_shorter_file(track):
    d, t = track
    dur = variants.probe_duration(d / "track.wav")
    hook = {"hook_id": "hx", "start_sec": round(dur - 5.0, 2)}
    out, n_cuts, length = variants.render(d, hook, t["beats"], "lyric", "")
    assert abs(length - 5.0) < 0.1 and n_cuts >= 1
    check_video(out, length)


def _render_all(d, t, workers):
    jobs = [(h, s) for h in t["hooks"] for s in variants.STYLES]
    t0 = time.time()
    if workers == 1:
        res = [variants.render(d, h, t["beats"], s, RO_CAPTION) for h, s in jobs]
    else:
        with ThreadPoolExecutor(workers) as ex:
            res = list(ex.map(lambda j: variants.render(d, j[0], t["beats"], j[1], RO_CAPTION), jobs))
    return res, time.time() - t0


def test_nine_variants_parallel(track, tmp_path):
    d, t = track
    work = tmp_path / "t"
    work.mkdir()
    shutil.copy(d / "track.wav", work / "track.wav")
    res, elapsed = _render_all(work, t, 3)
    assert len({r[0] for r in res}) == 9
    for out, _, length in res:
        check_video(out, length)
    print(f"\n9 variants, ThreadPoolExecutor(3): {elapsed:.1f}s")


@pytest.mark.skipif(not os.getenv("HOOKLAB_BENCH"), reason="set HOOKLAB_BENCH=1 to time 9 variants")
def test_bench_nine_variants(track, tmp_path):
    d, t = track
    shutil.copy(d / "track.wav", tmp_path / "track.wav")
    _, seq = _render_all(tmp_path, t, 1)
    _, par = _render_all(tmp_path, t, 3)
    print(f"\n9 variants: sequential {seq:.1f}s, ThreadPoolExecutor(3) {par:.1f}s")
