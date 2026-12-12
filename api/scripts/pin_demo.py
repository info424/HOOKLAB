"""Build cache/demo from a song with hand-picked hook start times (demo only; live uploads use the detector).

Run from api/:  PYTHONPATH=. .venv/bin/python scripts/pin_demo.py assets/dev/sos.mp3 "SOS" 0:13 1:53 2:16
Then commit api/cache/demo.
"""
import subprocess
import sys
import time

from fastapi.testclient import TestClient

from app import hooks, store
from app.main import app


def secs(t):
    m, _, s = t.partition(":")
    return float(m) * 60 + float(s) if s else float(m)


def main():
    path, title, pins = sys.argv[1], sys.argv[2], [secs(t) for t in sys.argv[3:]]
    if len(pins) != 3:
        sys.exit("need exactly 3 hook times (contract: exactly 3 hooks)")
    c = TestClient(app)
    with open(path, "rb") as f:
        r = c.post("/api/tracks", files={"file": (path.rsplit("/", 1)[-1], f, "audio/mpeg")}, data={"title": title})
    r.raise_for_status()
    tid = r.json()["track_id"]
    track = hooks.analyze(store.DATA / tid / "track.wav", tid, title, pins=pins)
    store.save(tid, "track.json", track)
    for h in track["hooks"]:
        print(f"  {h['hook_id']} {h['start_sec']:7.2f}-{h['end_sec']:7.2f} score={h['score']} {h['label']}")
    job = c.post(f"/api/tracks/{tid}/variants", json={}).json()
    t0 = time.time()
    while (job := c.get(f"/api/jobs/{job['job_id']}").json())["status"] not in ("done", "failed"):
        time.sleep(0.5)
    print(f"job {job['status']} {job['done']}/{job['total']} in {time.time() - t0:.1f}s {job['error'] or ''}")
    if job["status"] != "done":
        sys.exit(1)
    subprocess.run([sys.executable, "-m", "app.freeze", tid], check=True)


if __name__ == "__main__":
    main()
