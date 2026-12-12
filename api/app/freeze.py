"""Freeze a finished run into cache/demo (committed to git). Run from api/: python -m app.freeze t_8f3a1c

Deviations from the handoff:
- Paths come from store (anchored to api/), not the current working directory.
- track.wav is NOT copied (tens of MB, too big for git). Nothing needs it for "demo": the demo job is
  served from results.json and is never re-rendered. upload.* (the raw upload) is skipped too.
- ids and URLs are rewritten on the parsed JSON, not with a text replace.
- Refuses to freeze a track without results.json or with missing media; warns above 50 MB.
- Also refreshes data/demo so a running local server serves the new demo without a restart.
- v2: "?v=" cache-busting queries are stripped from media URLs; a rescore's model, model_params and
  score_default are dropped so the frozen demo starts on the default model.
- v2: a track with a user video also needs its proxy, filmstrip and video.json (the per-second features
  that segment re-scoring slices); they are checked and copied too.
- Wrapped: cache/demo/wrapped.{json,mp4,jpg} (the frozen demo Wrapped, made by scripts/make_wrapped_cache.py)
  are kept across a re-freeze.
"""
import json
import re
import shutil
import sys
from pathlib import Path

from . import store

KEEP = {".mp4", ".jpg"}
LIMIT_MB = 50
WRAPPED_FILES = ("wrapped.json", "wrapped.mp4", "wrapped.jpg")  # demo Wrapped: preserved, never frozen over


def _rewrite(o, tid):
    if isinstance(o, dict):
        return {k: ("demo" if k == "track_id" else _rewrite(v, tid)) for k, v in o.items()}
    if isinstance(o, list):
        return [_rewrite(x, tid) for x in o]
    if isinstance(o, str) and o.startswith(f"/media/{tid}/"):
        # drop a caption edit's cache-busting "?v=..." so the frozen URL names the file
        return "/media/demo/" + o[len(f"/media/{tid}/"):].split("?", 1)[0]
    return o


def freeze(tid, data: Path | None = None, dst: Path | None = None):
    """Copy data/<tid> into cache/demo as track "demo". Returns the total size in MB."""
    if not re.fullmatch(r"t_[0-9a-f]{6}", tid):
        raise SystemExit(f"Not a track id: {tid!r} (expected t_xxxxxx).")
    data = data or store.DATA
    dst = dst or store.CACHE
    src = data / tid
    docs = {}
    for name in ("track.json", "results.json"):
        p = src / name
        if not p.exists():
            raise SystemExit(f"{p} is missing: run the variants job for {tid} until it is done.")
        docs[name] = _rewrite(json.loads(p.read_text(encoding="utf-8")), tid)
    # v2: the demo always starts on the default model (a rescore is an explicit, per-visit action)
    res = docs["results.json"]
    res.pop("model", None)
    res.pop("model_params", None)
    for v in res.get("variants", []):
        v.pop("score_default", None)
    media = ["audio.mp3"] + [Path(v[k]).name for v in docs["results.json"]["variants"]
                             for k in ("video_url", "thumb_url")]
    video = docs["track.json"].get("video")
    if video:
        media += [Path(video[k]).name for k in ("video_url", "filmstrip_url")] + ["video.json"]
    missing = [m for m in media if not (src / m).exists()]
    if missing:
        raise SystemExit(f"Missing media in {src}: {', '.join(missing)}")

    keep = {n: (dst / n).read_bytes() for n in WRAPPED_FILES if (dst / n).is_file()}
    shutil.rmtree(dst, ignore_errors=True)
    dst.mkdir(parents=True)
    for n, raw in keep.items():
        (dst / n).write_bytes(raw)
    for f in src.iterdir():
        if f.name.startswith(".") or f.name in WRAPPED_FILES:  # temp files; the demo Wrapped is kept as is
            continue
        if f.name == "audio.mp3" or f.suffix in KEEP or (video and f.name == "video.json"):
            shutil.copy(f, dst / f.name)
    for name, obj in docs.items():
        (dst / name).write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")

    live = data / "demo"  # refresh the copy the server serves
    shutil.rmtree(live, ignore_errors=True)
    shutil.copytree(dst, live)

    mb = sum(f.stat().st_size for f in dst.iterdir()) / 1024 / 1024
    if mb > LIMIT_MB:
        print(f"WARNING: {dst} is {mb:.1f} MB (> {LIMIT_MB} MB). Re-encode at CRF 26-28 before committing.")
    return mb


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python -m app.freeze <track_id>")
    size = freeze(sys.argv[1])
    print(f"cache/demo ready ({size:.1f} MB). Commit it: git add api/cache/demo")
