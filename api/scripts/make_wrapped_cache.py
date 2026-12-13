"""Rebuild the committed Wrapped cache. Run from api/: python scripts/make_wrapped_cache.py

(a) cache/wrapped_personas/<video from personas.json> (+ .jpg): one generic video per persona, used under
    load (POST /api/wrapped with >= 3 renders running). The intro card is generic (no nickname, no stats),
    because the same video is shown to many fans.
(b) cache/demo/wrapped.{json,mp4,jpg}: the demo Wrapped (nickname "andrei", Night Owl), wrapped_id "demo".

Deterministic: fallback texts only (no LLM call), fixed seeds. Frozen videos use CRF 27 to stay small.
"""
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import store, wrapped  # noqa: E402

CRF = 27
COMBOS = {  # set combinations that produce each persona (checked below)
    "Night Owl": ["d1-main-1", "d1-arena-1", "d2-main-2", "d2-beach-1", "d3-main-1", "d3-beach-1", "d3-main-2"],
    "Marathoner": ["d1-main-1", "d1-beach-1", "d1-arena-1", "d2-main-1", "d2-main-2", "d2-arena-1",
                   "d3-main-1", "d3-arena-1", "d3-beach-1"],
    "Explorer": ["d1-main-1", "d1-beach-1", "d1-arena-1"],
    "Frontliner": ["d1-main-1", "d2-main-1", "d3-main-1"],
}
DEMO = {"nickname": "andrei", "set_ids": COMBOS["Night Owl"], "track_id": "demo", "hook_id": "h1"}


def main():
    store.install_demo()   # data/demo has the demo track's audio.mp3 + beats
    track, hook = wrapped._hook("demo", "h1")
    audio = store.DATA / "demo" / "audio.mp3"
    out_dir = store.PERSONA_CACHE
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, ids in COMBOS.items():
        got = wrapped.persona(wrapped.stats(ids), ids)
        assert got == name, f"{ids} gives {got}, not {name}"
        dst = out_dir / wrapped.personas()[name]["video"]
        with tempfile.TemporaryDirectory() as tmp:
            mp4 = Path(tmp) / "p.mp4"
            wrapped.render(mp4, name, ids, audio, hook["start_sec"], track.get("beats") or [],
                           [("Wrapped-ul tău", 64, 0.40), ("Beach, Please!", 76, 0.52)],
                           wrapped.outro_card(name), crf=CRF)
            shutil.copy(mp4, dst)
            shutil.copy(mp4.with_suffix(".jpg"), dst.with_suffix(".jpg"))
        print(f"{dst.name}: {dst.stat().st_size / 1e6:.2f} MB")

    doc = wrapped.build("demo", DEMO, force_fallback=True, crf=CRF)
    assert doc["persona"]["name"] == "Night Owl"
    for name in ("wrapped.json", "wrapped.mp4", "wrapped.jpg"):
        shutil.copy(store.DATA / "demo" / name, store.CACHE / name)
    store.install_wrapped_personas()
    print(f"cache/demo: {sum(f.stat().st_size for f in store.CACHE.iterdir()) / 1e6:.1f} MB, "
          f"cache/wrapped_personas: {sum(f.stat().st_size for f in out_dir.iterdir()) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
