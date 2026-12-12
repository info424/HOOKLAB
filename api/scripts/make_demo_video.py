"""SUPERSEDED for the frozen demo by scripts/make_concert_demo.py (user decision 2026-12-12); kept for reference.

Build the demo track's video from the team's b-roll and freeze it into cache/demo.

Run from api/:  .venv/bin/python scripts/make_demo_video.py

Takes a few seconds from each of the 12 team-filmed clips in assets/broll (Art. 9.2: only footage
filmed by the team), concatenates them into a ~60 s vertical video, analyses it with videos.analyze_video
(small 540 px proxy at CRF 30 so the committed folder stays small) and writes into cache/demo:
video-<token>.mp4, filmstrip-<token>.jpg, video.json and the `video` object inside track.json.
results.json is left as is. data/demo is refreshed too when it exists (a running server picks it up).
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import store, videos  # noqa: E402

# seconds taken from each clip, in order (sum = 60 s); skip the first second of every clip
TAKE = [4, 6, 5, 7, 3, 5, 6, 4, 5, 6, 4, 5]
SKIP = 1.0


def build_source(out):
    clips = sorted((store.ROOT / "assets" / "broll").glob("*.mp4"))
    if len(clips) < len(TAKE):
        raise SystemExit(f"Need {len(TAKE)} b-roll clips in assets/broll, found {len(clips)}.")
    args, graph = [], ""
    for i, (clip, sec) in enumerate(zip(clips, TAKE)):
        args += ["-ss", str(SKIP), "-t", str(sec), "-i", str(clip)]
        graph += (f"[{i}:v]scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,"
                  f"setsar=1,fps=30[v{i}];")
    graph += "".join(f"[v{i}]" for i in range(len(TAKE))) + f"concat=n={len(TAKE)}:v=1:a=0[o]"
    subprocess.run(["ffmpeg", "-y", "-nostdin", "-loglevel", "error", *args, "-filter_complex", graph,
                    "-map", "[o]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", str(out)], check=True)


def main(cache=store.CACHE, live=store.DATA / "demo"):
    track_path = cache / "track.json"
    track = json.loads(track_path.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        src = tmp / "source.mp4"
        build_source(src)
        work = tmp / "out"
        work.mkdir()
        feats = videos.analyze_video(src, work, proxy_short=540, crf=30)
        for old in list(cache.glob("video-*.mp4")) + list(cache.glob("filmstrip-*.jpg")):
            old.unlink()
        for f in (feats["proxy"], feats["filmstrip"], "video.json"):
            shutil.copy(work / f, cache / f)
    track["video"] = videos.track_video("demo", feats)
    track_path.write_text(json.dumps(track, ensure_ascii=False), encoding="utf-8")
    if live.exists():
        for old in list(live.glob("video-*.mp4")) + list(live.glob("filmstrip-*.jpg")):
            old.unlink()
        for f in (feats["proxy"], feats["filmstrip"], "video.json", "track.json"):
            shutil.copy(cache / f, live / f)
    mb = sum(f.stat().st_size for f in cache.iterdir()) / 1024 / 1024
    print(f"demo video: {feats['duration_sec']} s, segments:")
    for s in track["video"]["segments"]:
        print(f"  {s['segment_id']} {s['start_sec']}-{s['end_sec']} s  score {s['score']}  {s['label']}")
    print(f"cache/demo is {mb:.1f} MB. Commit it: git add api/cache/demo")


if __name__ == "__main__":
    main()
