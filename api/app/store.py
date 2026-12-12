"""Disk layout, absolute media URLs, JSON read/write. Follows the handoff.

Deviation: paths are anchored to the api/ folder instead of the current working directory,
so the server and tests behave the same no matter where they are started from.
"""
import json
import os
import shutil
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # api/
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)
CACHE = ROOT / "cache" / "demo"
BASE = os.getenv("PUBLIC_BASE_URL", "http://localhost:8000").rstrip("/")

INTERNAL_KEYS = ("beats", "notes", "facts", "model_params", "audio_feats")  # v2: re-score inputs, rescore snapshot

# v2: one lock for every writer of a track's results.json / track.json (caption edit, rescore, segments,
# demo reset), so concurrent requests never interleave and lose each other's writes.
WRITE_LOCK = threading.RLock()


def track_dir(tid):
    d = DATA / tid
    d.mkdir(parents=True, exist_ok=True)
    return d


def save(tid, name, obj):
    (track_dir(tid) / name).write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")


def load(tid, name):
    p = DATA / tid / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def with_urls(o):
    """Turn "/media/..." into absolute URLs, recursively; drop internal fields."""
    if isinstance(o, dict):
        return {k: with_urls(v) for k, v in o.items() if k not in INTERNAL_KEYS}
    if isinstance(o, list):
        return [with_urls(x) for x in o]
    if isinstance(o, str) and o.startswith("/media/"):
        return BASE + o
    return o


def track_json(tid):
    return with_urls(load(tid, "track.json"))


def install_demo():
    """Copy the committed cache/demo into data/demo at startup."""
    if CACHE.exists() and any(CACHE.iterdir()):
        shutil.copytree(CACHE, DATA / "demo", dirs_exist_ok=True)


PERSONA_CACHE = ROOT / "cache" / "wrapped_personas"


def install_wrapped_personas():
    """Wrapped: copy the pre-rendered persona videos into data/wrapped_personas (served under /media)."""
    if PERSONA_CACHE.exists() and any(PERSONA_CACHE.iterdir()):
        shutil.copytree(PERSONA_CACHE, DATA / "wrapped_personas", dirs_exist_ok=True)
