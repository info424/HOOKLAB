"""Hook detection + POST/GET /api/tracks against the contract, on a synthetic song.

The synthetic song is a test fixture only (not demo material): quiet verses with a sparse beat,
and a loud chorus with dense drums that comes back 3 times.
"""
import shutil
import time

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient

from app import store
from app.main import app

client = TestClient(app)
SR = 22050
BPM = 120
CHORUSES = [(30, 50), (80, 100), (130, 150)]
DURATION = 165


def _tone(freqs, n, amp):
    t = np.arange(n) / SR
    return amp * sum(np.sin(2 * np.pi * f * t) for f in freqs) / len(freqs)


def _kick(n):
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * 60 * t) * np.exp(-t * 25)


def make_song(path, duration=DURATION):
    y = np.zeros(int(duration * SR))
    beat = 60 / BPM
    for sec in range(0, duration, 2):
        chorus = any(a <= sec < b for a, b in CHORUSES)
        chord = [330, 415, 494] if chorus else [220, 262, 330]
        seg = slice(sec * SR, min((sec + 2) * SR, len(y)))
        y[seg] += _tone(chord, seg.stop - seg.start, 0.5 if chorus else 0.12)
    k = _kick(int(0.25 * SR))
    for i, t in enumerate(np.arange(0, duration, beat / 2)):
        chorus = any(a <= t < b for a, b in CHORUSES)
        if not chorus and i % 4:  # verses: kick every 2 beats; chorus: every half beat
            continue
        s = int(t * SR)
        e = min(s + len(k), len(y))
        y[s:e] += k[: e - s] * (0.8 if chorus else 0.3)
    sf.write(path, (y / np.abs(y).max() * 0.9).astype(np.float32), SR)
    return path


@pytest.fixture(scope="module")
def uploaded(tmp_path_factory):
    wav = make_song(tmp_path_factory.mktemp("audio") / "song.wav")
    t0 = time.time()
    with open(wav, "rb") as f:
        r = client.post("/api/tracks", files={"file": ("song.wav", f, "audio/wav")},
                        data={"title": "Test", "notes": "la la la"})
    elapsed = time.time() - t0
    assert r.status_code == 200, r.text
    body = r.json()
    yield body, elapsed
    shutil.rmtree(store.DATA / body["track_id"], ignore_errors=True)


def test_track_shape(uploaded):
    t, _ = uploaded
    assert set(t) == {"track_id", "title", "duration_sec", "bpm", "audio_url", "waveform", "hooks"}
    assert t["track_id"].startswith("t_") and t["title"] == "Test"
    assert abs(t["duration_sec"] - DURATION) < 0.5
    assert t["audio_url"].startswith("http") and t["audio_url"].endswith(f"/media/{t['track_id']}/audio.mp3")
    assert len(t["waveform"]) == 400 and all(0 <= v <= 1 for v in t["waveform"])


def test_hooks_follow_contract(uploaded):
    t, _ = uploaded
    hs = t["hooks"]
    assert [h["hook_id"] for h in hs] == ["h1", "h2", "h3"]
    assert [h["score"] for h in hs] == sorted((h["score"] for h in hs), reverse=True)
    for h in hs:
        assert set(h) == {"hook_id", "start_sec", "end_sec", "score", "label", "reason"}
        assert 8 <= h["end_sec"] - h["start_sec"] <= 15
        assert 0 <= h["start_sec"] and h["end_sec"] <= t["duration_sec"]
        assert isinstance(h["score"], int) and 0 <= h["score"] <= 100
        assert h["label"] in {"Refren", "Drop", "Vers puternic"} and h["reason"]


def test_hooks_land_on_choruses(uploaded):
    t, _ = uploaded
    for h in t["hooks"]:
        mid = (h["start_sec"] + h["end_sec"]) / 2
        assert any(a <= mid <= b for a, b in CHORUSES), h


def test_fast_enough(uploaded):
    _, elapsed = uploaded
    assert elapsed < 20, f"analysis took {elapsed:.1f}s, contract says 5-20s"


def test_get_track_roundtrip(uploaded):
    t, _ = uploaded
    r = client.get(f"/api/tracks/{t['track_id']}")
    assert r.status_code == 200 and r.json() == t
    assert "beats" not in r.json() and "notes" not in r.json()


def test_audio_is_served(uploaded):
    t, _ = uploaded
    r = client.get(f"/media/{t['track_id']}/audio.mp3")
    assert r.status_code == 200 and len(r.content) > 10_000


def test_unknown_track_404():
    r = client.get("/api/tracks/t_ffffff")
    assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"
    assert client.get("/api/tracks/..").status_code == 404


def test_bad_audio_rejected():
    r = client.post("/api/tracks", files={"file": ("x.mp3", b"not audio at all" * 100, "audio/mpeg")})
    assert r.status_code == 400 and r.json()["error"]["code"] == "BAD_AUDIO"


def test_too_short_rejected(tmp_path):
    wav = tmp_path / "short.wav"
    sf.write(wav, np.zeros(SR * 5, dtype=np.float32), SR)
    with open(wav, "rb") as f:
        r = client.post("/api/tracks", files={"file": ("short.wav", f, "audio/wav")})
    assert r.status_code == 400 and r.json()["error"]["code"] == "BAD_AUDIO"


def test_too_large_rejected():
    r = client.post("/api/tracks", files={"file": ("big.wav", b"0" * (20 * 1024 * 1024 + 1), "audio/wav")})
    assert r.status_code == 413 and r.json()["error"]["code"] == "TOO_LARGE"


def test_missing_file_uses_error_shape():
    r = client.post("/api/tracks", data={"title": "x"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "BAD_AUDIO"


def test_pins_choose_hooks_but_keep_contract(tmp_path):
    from app import hooks
    wav = make_song(tmp_path / "pins.wav")
    t = hooks.analyze(wav, "t_000000", "Pins", pins=[5, 60, 110])     # verses, not the choruses
    hs = t["hooks"]
    assert [h["hook_id"] for h in hs] == ["h1", "h2", "h3"]
    assert [h["score"] for h in hs] == sorted((h["score"] for h in hs), reverse=True)
    assert sorted(round(h["start_sec"]) // 10 for h in hs) == [0, 6, 11]   # near 5, 60, 110 (beat-snapped)
    for h in hs:
        assert 8 <= h["end_sec"] - h["start_sec"] <= 15
