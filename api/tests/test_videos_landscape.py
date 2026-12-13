"""v2 user video, landscape sources (center crop to 9:16), video-stream duration and segment spacing.

Synthetic clips are made with ffmpeg lavfi in temp dirs (never committed, never in assets/).
"""
import random

import numpy as np
import pytest

from app import variants, videos
from tests.test_videos import check_segments, ff, make_video, probe


def vstream(path):
    return [s for s in probe(path)["streams"] if s["codec_type"] == "video"][0]


def disjoint(segs):
    spans = sorted((s["start_sec"], s["end_sec"]) for s in segs)
    return all(b[0] >= a[1] - 1e-6 for a, b in zip(spans, spans[1:]))


def overlay_clip(path, xs, d=6):
    """1920x1080 static gray frame with moving testsrc2 strips (600 px wide) at the given x offsets."""
    args = ["-f", "lavfi", "-i", f"color=c=gray:s=1920x1080:r=15:d={d}"]
    graph, last = "", "0:v"
    for i, x in enumerate(xs, 1):
        args += ["-f", "lavfi", "-i", f"testsrc2=s=600x1080:r=15:d={d}"]
        graph += f"[{last}][{i}:v]overlay=x={x}:y=0[o{i}];"
        last = f"o{i}"
    ff(*args, "-filter_complex", graph.rstrip(";"), "-map", f"[{last}]", "-c:v", "libx264", "-preset",
       "ultrafast", "-pix_fmt", "yuv420p", str(path))
    return path


@pytest.fixture(scope="module")
def landscape(tmp_path_factory):
    """18 s of 1920x1080 (the demo's shape): moving, static, moving parts."""
    d = tmp_path_factory.mktemp("land")
    src = make_video(d / "land.mp4", size="1920x1080",
                     parts=(("testsrc2", 6), ("color=c=gray", 5), ("mandelbrot", 7)))
    out = d / "out"
    out.mkdir()
    return out, videos.analyze_video(src, out)


def test_landscape_analysis(landscape):
    out, f = landscape
    assert abs(f["duration_sec"] - 18) < 0.3
    assert len(f["activity"]) == 400 and len(f["motion"]) == 18
    v = vstream(out / f["proxy"])
    # the source's full 1080 px height, but only the center 9:16 crop is kept (a full 1080p proxy
    # used 3x the memory and got the API killed on Railway)
    assert (v["width"], v["height"]) == (606, 1080)
    strip = vstream(out / f["filmstrip"])           # the filmstrip stays the full 16:9 frame
    assert strip["height"] == videos.FILMSTRIP_H
    assert abs(strip["width"] / videos.FILMSTRIP_FRAMES / strip["height"] - 16 / 9) < 0.05
    segs = videos.pick_segments(f, f["duration_sec"])
    check_segments(segs, f["duration_sec"])
    assert disjoint(segs)
    assert all(5 - 0.01 <= s["end_sec"] - s["start_sec"] <= 6 + 0.01 for s in segs)
    assert segs[0]["score"] >= max(segs[1]["score"], segs[2]["score"])


def test_landscape_small_source_not_upscaled(tmp_path):
    """A 1280x720 source keeps its height (the source cannot give more), cut to the center 9:16;
    portrait is unchanged (720 wide)."""
    src = make_video(tmp_path / "small.mp4", size="1280x720", parts=(("testsrc2", 6),))
    f = videos.analyze_video(src, tmp_path)
    assert (vstream(tmp_path / f["proxy"])["width"], vstream(tmp_path / f["proxy"])["height"]) == (404, 720)
    src = make_video(tmp_path / "tall.mp4", size="1080x1920", parts=(("testsrc2", 6),))
    out = tmp_path / "p"
    out.mkdir()
    f = videos.analyze_video(src, out)
    assert (vstream(out / f["proxy"])["width"], vstream(out / f["proxy"])["height"]) == (720, 1280)


def test_render_landscape_footage(landscape, tmp_path, monkeypatch):
    monkeypatch.setattr(variants, "BROLL", [])
    ff("-f", "lavfi", "-i", "sine=f=220:d=30", "-ac", "1", "-ar", "22050", str(tmp_path / "track.wav"))
    out, f = landscape
    seg = videos.pick_segments(f, f["duration_sec"])[0]
    beats = [round(0.5 * i, 3) for i in range(60)]
    path, n_cuts, length = variants.render(tmp_path, {"hook_id": "h1", "start_sec": 2.0}, beats, "punch", "test",
                                           footage=(str(out / f["proxy"]), seg["start_sec"], seg["end_sec"]))
    want = seg["end_sec"] - seg["start_sec"]
    assert abs(length - want) < 0.05 and n_cuts >= 1
    v = vstream(path)
    assert (v["width"], v["height"]) == (720, 1280)
    assert abs(float(probe(path)["format"]["duration"]) - length) < 0.15


def test_motion_measured_on_center_crop(tmp_path):
    """Only the sides move (cut away by the 9:16 crop) vs only the center moves."""
    sides = overlay_clip(tmp_path / "sides.mp4", [0, 1320])
    center = overlay_clip(tmp_path / "center.mp4", [660])
    (tmp_path / "s").mkdir(), (tmp_path / "c").mkdir()
    fs = videos.analyze_video(sides, tmp_path / "s")
    fc = videos.analyze_video(center, tmp_path / "c")
    assert np.mean(fs["motion"]) < 0.25 * np.mean(fc["motion"])
    assert videos.score_segment(fs, 0, 6)["breakdown"]["motion"] < videos.score_segment(fc, 0, 6)["breakdown"]["motion"]


def test_video_shorter_than_audio(tmp_path):
    """8 s of picture, 30 s of audio: the duration is the video's, segments never go past the picture."""
    src = tmp_path / "av.mp4"
    ff("-f", "lavfi", "-i", "testsrc2=s=320x180:r=15:d=8", "-f", "lavfi", "-i", "sine=f=440:d=30",
       "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", str(src))
    assert float(probe(src)["format"]["duration"]) > 25          # the container says 30 s
    assert abs(videos.probe(src) - 8) < 0.2
    f = videos.analyze_video(src, tmp_path)
    assert abs(f["duration_sec"] - 8) < 0.3 and len(f["motion"]) == 8
    segs = videos.pick_segments(f, f["duration_sec"])
    check_segments(segs, f["duration_sec"])
    assert max(s["end_sec"] for s in segs) <= 8.3


def features(n, peak=None, seed=0):
    rnd = random.Random(seed)
    m = [rnd.uniform(0.0, 0.02) for _ in range(n)]
    if peak:
        for i in range(*peak):
            m[i] = 0.08
    return {"motion": m, "cuts": [0] * n, "sharpness": [500.0] * n, "brightness": [0.5] * n, "motion_norm": 0.05}


def test_spacing_24s():
    """Before: a 24 s video got v2 = v1 shifted 0.5-1 s (3-11 and 4-12). Now 3 disjoint windows."""
    f = features(24, peak=(3, 12))
    segs = videos.pick_segments(f, 24.0)
    check_segments(segs, 24.0)
    assert disjoint(segs)
    assert segs[0]["score"] >= max(segs[1]["score"], segs[2]["score"])


@pytest.mark.parametrize("duration", [15.0, 16.0, 17.5, 18.0, 20.0, 24.0, 30.0, 39.0, 45.0, 90.0, 180.0])
@pytest.mark.parametrize("seed", range(4))
def test_disjoint_whenever_they_fit(duration, seed):
    n = int(np.ceil(duration))
    peak_at = random.Random(seed).randrange(0, n - 4)
    segs = videos.pick_segments(features(n, peak=(peak_at, peak_at + 4), seed=seed), duration)
    check_segments(segs, duration)
    assert disjoint(segs)
    assert segs[0]["score"] >= max(segs[1]["score"], segs[2]["score"])


@pytest.mark.parametrize("duration", [10.0, 12.0, 14.0])
def test_short_video_keeps_some_spacing(duration):
    """Under 15 s three disjoint 5 s windows do not fit: overlap is allowed, but starts stay >= win/4 apart."""
    n = int(np.ceil(duration))
    segs = videos.pick_segments(features(n, peak=(2, 6)), duration)
    check_segments(segs, duration)
    starts = sorted(s["start_sec"] for s in segs)
    win = videos._window(duration)
    assert all(b - a >= win / 4 - 1e-6 for a, b in zip(starts, starts[1:]))


def test_ffmpeg_threads_are_capped(tmp_path, monkeypatch):
    """The analysis is three simple passes (no split graph that queues full-size frames), and none of them
    sizes ffmpeg's thread pools from the host's core count (memory on Railway)."""
    src = make_video(tmp_path / "wide.mp4", size="1280x720", parts=(("testsrc2", 6),))
    seen = []
    real = videos.subprocess.run

    def spy(cmd, *a, **k):
        seen.append(list(cmd))
        return real(cmd, *a, **k)

    monkeypatch.setattr(videos.subprocess, "run", spy)
    videos.analyze_video(src, tmp_path)
    passes = [c for c in seen if c[0] == "ffmpeg"]
    assert len(passes) == 3
    for cmd in passes:
        assert "-filter_complex" not in cmd and "split" not in " ".join(cmd)
        assert cmd[cmd.index("-threads") + 1] == videos.FF_THREADS == "2"
        assert cmd.index("-threads") < cmd.index("-i")            # decoder threads are capped
    assert passes[0].count("-threads") == 2                        # and so is the x264 encoder
    assert passes[2][passes[2].index("-i") + 1].endswith(".mp4") and "pipe:1" in passes[2]   # analysis reads the proxy
