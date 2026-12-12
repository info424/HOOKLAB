"""Rebuild the frozen demo around the approved horizontal concert clip (user decision, 2026-12-12).

The demo track keeps SOS and its pinned hooks (0:13, 1:53, 2:16). Its video becomes seconds 22-40 of
api/assets/dev/concert_raw_02_small.mp4 (1920x1080, 16:9; the first 22 s are a desktop/YouTube screen
recording and are never used). The 9 demo clips are cut from that video's 3 segments, center-cropped to
9:16, with the SOS audio from each paired hook (segments: WINDOWS, overlapping by user decision), then frozen into cache/demo with facts and caption_analysis.

Run from api/:  PYTHONPATH=. .venv/bin/python scripts/make_concert_demo.py
"""
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import freeze, jobs, store, videos  # noqa: E402

SOURCE = ROOT / "assets" / "dev" / "concert_raw_02_small.mp4"
START, END = 22.0, 40.0   # clean concert footage only (user decision)
TID = "t_c0dec0"
# Demo segments (user decision): about 10 s each, overlapping, so clips are long enough for the length band.
# The automatic picker keeps segments disjoint, which on 18 s of footage gives only 5 s clips.
WINDOWS = [(0.0, 10.0), (4.0, 14.0), (8.0, 18.0)]


def demo_segments(feats):
    """Score the fixed windows; v1 = best, array ordered v1, v2, v3 (contract)."""
    dur = feats["duration_sec"]
    scored = [(a, min(b, dur), videos.score_segment(feats, a, min(b, dur))) for a, b in WINDOWS]
    scored.sort(key=lambda x: -x[2]["score"])
    return [{"segment_id": f"v{i + 1}", "start_sec": round(a, 2), "end_sec": round(b, 2), **sc}
            for i, (a, b, sc) in enumerate(scored)]


def main():
    if not SOURCE.exists():
        raise SystemExit(f"Missing {SOURCE}")
    d = store.DATA / TID
    shutil.rmtree(d, ignore_errors=True)
    # start from the frozen demo: SOS audio, pinned hooks, beats
    shutil.copytree(store.CACHE, d)
    for f in d.iterdir():
        if f.suffix in (".mp4", ".jpg") or f.name in ("results.json", "video.json"):
            f.unlink()
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(d / "audio.mp3"), "-ac", "1", "-ar", "22050",
                    str(d / "track.wav")], check=True)
    track = json.loads((d / "track.json").read_text(encoding="utf-8"))
    track["track_id"] = TID
    track = json.loads(json.dumps(track).replace("/media/demo/", f"/media/{TID}/"))

    trimmed = d / ".concert-trim.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", str(START), "-to", str(END), "-i", str(SOURCE),
                    "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", str(trimmed)], check=True)
    t0 = time.time()
    feats = videos.analyze_video(trimmed, d, proxy_short=540, crf=30)
    trimmed.unlink()
    track["video"] = videos.track_video(TID, feats)
    track["video"]["segments"] = demo_segments(feats)
    store.save(TID, "track.json", track)
    print(f"video analysed in {time.time() - t0:.1f} s:",
          [(s["segment_id"], s["start_sec"], s["end_sec"], s["score"]) for s in track["video"]["segments"]])

    t0 = time.time()
    job = jobs.start(track, [h["hook_id"] for h in track["hooks"]])
    while (j := jobs.get(job["job_id"]))["status"] not in ("done", "failed"):
        time.sleep(0.5)
    if j["status"] != "done":
        raise SystemExit(f"job failed: {j['error']}")
    print(f"9 clips rendered in {time.time() - t0:.1f} s")
    (d / "track.wav").unlink()
    # keep cache/demo under freeze.LIMIT_MB: the frozen clips are re-encoded at CRF 27 (CLAUDE.md: 26-28)
    for f in sorted(d.glob("h[1-3]-*.mp4")):
        tmp = f.with_name(".re-" + f.name)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(f), "-c:v", "libx264", "-preset", "slow",
                        "-crf", "27", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", str(tmp)],
                       check=True)
        tmp.replace(f)
    for v in jobs.get(job["job_id"])["variants"]:
        print(f"  {v['variant_id']:9} {v['score']:3}  {v['caption']}")
    mb = freeze.freeze(TID)
    print(f"cache/demo frozen: {mb:.1f} MB")
    shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    main()
