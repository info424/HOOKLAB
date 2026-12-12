"""HOOKLAB API. Routes are added step by step; see CONTRACT.md for the full surface."""
import json
import math
import os
import re
import shutil
import subprocess
import uuid

import soundfile as sf

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import hooks, jobs, store, videos

app = FastAPI(title="HOOKLAB")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip()],
    allow_origin_regex=os.getenv("CORS_ORIGIN_REGEX", r"^https://hooklab(-[a-z0-9-]+)?\.vercel\.app$"),
    allow_methods=["*"],
    allow_headers=["*"],
)
store.install_demo()  # cache/demo -> data/demo on startup
app.mount("/media", StaticFiles(directory=store.DATA), name="media")


def err(status, code, msg):
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": msg}})


# Keep every error in the contract shape, including FastAPI's own 404/422.
@app.exception_handler(StarletteHTTPException)
async def http_error(_, exc: StarletteHTTPException):
    if exc.status_code == 404:
        return err(404, "NOT_FOUND", "Resursa nu există.")
    return err(exc.status_code, "PIPELINE_FAILED", str(exc.detail))


@app.exception_handler(RequestValidationError)
async def validation_error(_, exc: RequestValidationError):
    return err(400, "BAD_AUDIO", "Cerere invalidă: lipsește fișierul sau un câmp are format greșit.")


@app.exception_handler(Exception)
async def unhandled_error(_, exc: Exception):
    return err(500, "PIPELINE_FAILED", "Eroare internă pe server.")


@app.get("/api/health")
def health():
    return {"status": "ok"}


MAX_UPLOAD = 20 * 1024 * 1024
AUDIO_EXT = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg"}
TRACK_ID = re.compile(r"^(demo|t_[0-9a-f]{6})$")


def _ingest(raw: bytes, filename: str, title: str, notes: str):
    """Blocking work (ffmpeg + librosa). Runs in a worker thread so polls stay responsive."""
    tid = "t_" + uuid.uuid4().hex[:6]
    d = store.track_dir(tid)
    ext = os.path.splitext(filename)[1].lower()
    src = d / ("upload" + (ext if ext in AUDIO_EXT else ".bin"))
    src.write_bytes(raw)
    try:
        subprocess.run(["ffmpeg", "-y", "-i", str(src), "-ac", "1", "-ar", "22050", str(d / "track.wav")],
                       check=True, capture_output=True)
        subprocess.run(["ffmpeg", "-y", "-i", str(src), "-b:a", "192k", str(d / "audio.mp3")],
                       check=True, capture_output=True)
    except subprocess.CalledProcessError:
        shutil.rmtree(d, ignore_errors=True)
        return err(400, "BAD_AUDIO", "Nu pot citi fișierul audio.")
    if sf.info(str(d / "track.wav")).duration < hooks.MIN_DURATION:
        shutil.rmtree(d, ignore_errors=True)
        return err(400, "BAD_AUDIO", "Piesa e prea scurtă: are nevoie de cel puțin 20 de secunde.")
    track = hooks.analyze(d / "track.wav", tid, title or filename or "Piesă fără titlu", notes)
    store.save(tid, "track.json", track)
    return store.with_urls(track)


@app.post("/api/tracks")
async def create_track(file: UploadFile = File(...), title: str = Form(""), notes: str = Form("")):
    if os.getenv("DEMO_MODE") == "cache":  # stage safety net
        t = store.track_json("demo")
        return t if t else err(404, "NOT_FOUND", "Piesa demo nu e în cache.")
    raw = await file.read()
    if len(raw) > MAX_UPLOAD:
        return err(413, "TOO_LARGE", "Fișierul are peste 20 MB.")
    if not raw:
        return err(400, "BAD_AUDIO", "Fișierul e gol.")
    return await run_in_threadpool(_ingest, raw, file.filename or "", title, notes)


@app.get("/api/tracks/{tid}")
def get_track(tid: str):
    t = store.load(tid, "track.json") if TRACK_ID.match(tid) else None
    return store.with_urls(t) if t else err(404, "NOT_FOUND", "Track inexistent.")


def _hook_ids(body, track):
    """Parse the optional {"hook_ids": [...]} body. Returns (hook_ids, error_response)."""
    known = [h["hook_id"] for h in track["hooks"]]
    if body is None:
        return known, None
    if not isinstance(body, dict):
        return None, err(400, "BAD_AUDIO", "Cerere invalidă: corpul trebuie să fie un obiect JSON.")
    ids = body.get("hook_ids")
    if not ids:  # missing, null or [] -> all hooks
        return known, None
    if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
        return None, err(400, "BAD_AUDIO", "Cerere invalidă: hook_ids trebuie să fie o listă de texte.")
    unknown = [i for i in ids if i not in known]
    if unknown:
        return None, err(404, "NOT_FOUND", f"Hook inexistent: {', '.join(unknown)}.")
    return list(dict.fromkeys(ids)), None  # dedupe, keep order


@app.post("/api/tracks/{tid}/variants", status_code=202)
async def start_variants(tid: str, request: Request):
    t = store.load(tid, "track.json") if TRACK_ID.match(tid) else None
    if not t:
        return err(404, "NOT_FOUND", "Track inexistent.")
    raw = await request.body()
    try:
        body = json.loads(raw) if raw.strip() else None
    except ValueError:
        return err(400, "BAD_AUDIO", "Cerere invalidă: corpul nu e JSON valid.")
    hook_ids, e = _hook_ids(body, t)
    if e:
        return e
    try:
        return jobs.start(t, hook_ids)  # "demo" -> a job already "done", from the cache
    except jobs.DemoNotCached:
        return err(409, "NOT_READY", "Rezultatele piesei demo nu sunt în cache.")


@app.get("/api/jobs/{jid}")
def get_job(jid: str):
    j = jobs.get(jid)
    return j if j else err(404, "NOT_FOUND", "Job inexistent.")


@app.get("/api/tracks/{tid}/results")
def get_results(tid: str):
    if not TRACK_ID.match(tid) or not store.load(tid, "track.json"):
        return err(404, "NOT_FOUND", "Track inexistent.")
    r = None if jobs.running(tid) else store.load(tid, "results.json")
    return store.with_urls(r) if r else err(409, "NOT_READY", "Variantele nu sunt gata.")


# ---------------------------------------------------------------------------
# v2 routes. Each block has one owner; replace the stub body inside your block only.
# Stubs answer in the contract error shape so the frontend can build against them.
# ---------------------------------------------------------------------------
def _todo():
    return err(501, "PIPELINE_FAILED", "Funcția nu e gata încă.")


# --- v2 block A: caption edit (agent A) ---
@app.patch("/api/tracks/{tid}/variants/{vid}")
async def edit_caption(tid: str, vid: str, request: Request):
    return _todo()
# --- end block A ---


# --- v2 block B: user video (agent B) ---
MAX_VIDEO = 100 * 1024 * 1024
VIDEO_EXT = {".mp4", ".mov", ".m4v"}
VIDEO_TYPES = {"video/mp4", "video/quicktime", "video/x-m4v"}
SEGMENT_IDS = ("v1", "v2", "v3")


def _video_ingest(tid, src):
    """Blocking (ffprobe + one ffmpeg pass). Runs in a worker thread. Always removes the raw upload."""
    d = store.track_dir(tid)
    try:
        feats = videos.analyze_video(src, d)
    except videos.BadVideo as e:
        return err(400, "BAD_VIDEO", str(e))
    except Exception:
        return err(400, "BAD_VIDEO", "Nu pot procesa video-ul. Încearcă alt fișier mp4 sau mov.")
    finally:
        src.unlink(missing_ok=True)
    track = store.load(tid, "track.json")
    old = (track.get("video") or {}) if track else {}
    track["video"] = videos.track_video(tid, feats)
    store.save(tid, "track.json", track)
    for key in ("video_url", "filmstrip_url"):  # drop the previous upload's files
        name = str(old.get(key, "")).rsplit("/", 1)[-1]
        if name and name not in (feats["proxy"], feats["filmstrip"]):
            (d / name).unlink(missing_ok=True)
    return store.with_urls(track)


@app.post("/api/tracks/{tid}/video")
async def upload_video(tid: str, file: UploadFile | None = File(None), rights: str = Form("")):
    t = store.load(tid, "track.json") if TRACK_ID.match(tid) else None
    if not t:
        return err(404, "NOT_FOUND", "Track inexistent.")
    if rights != "1":
        return err(400, "BAD_VIDEO", "Confirmă că ai drepturile asupra acestui video.")
    if file is None or not getattr(file, "filename", None):
        return err(400, "BAD_VIDEO", "Lipsește fișierul video.")
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in VIDEO_EXT and (file.content_type or "").lower() not in VIDEO_TYPES:
        return err(400, "BAD_VIDEO", "Format nepermis: trimite un fișier mp4 sau mov.")
    if jobs.running(tid):
        return err(409, "NOT_READY", "Variantele se generează acum. Încarcă video-ul după ce termină.")
    src = store.track_dir(tid) / f".upload-video-{uuid.uuid4().hex[:6]}{ext if ext in VIDEO_EXT else '.mp4'}"
    size = 0
    try:
        with open(src, "wb") as out:  # stream in 1 MB chunks, never the whole file in memory
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_VIDEO:
                    raise OverflowError
                out.write(chunk)
    except OverflowError:
        src.unlink(missing_ok=True)
        return err(413, "TOO_LARGE", "Video-ul are peste 100 MB.")
    except Exception:
        src.unlink(missing_ok=True)
        raise
    if size == 0:
        src.unlink(missing_ok=True)
        return err(400, "BAD_VIDEO", "Fișierul video e gol.")
    return await run_in_threadpool(_video_ingest, tid, src)


def _parse_segments(body, video):
    """Validate {"segments": [{segment_id, start_sec, end_sec}, ...]}. Returns (items, error message)."""
    if not isinstance(body, dict) or not isinstance(body.get("segments"), list):
        return None, "Cerere invalidă: trimite {\"segments\": [...]}."
    items = body["segments"]
    if not 1 <= len(items) <= 3:
        return None, "Trimite între 1 și 3 segmente."
    dur = float(video["duration_sec"])
    known = {s["segment_id"] for s in video["segments"]}
    seen, out = set(), []
    for it in items:
        if not isinstance(it, dict):
            return None, "Cerere invalidă: fiecare segment trebuie să fie un obiect."
        sid, a, b = it.get("segment_id"), it.get("start_sec"), it.get("end_sec")
        if sid not in known or sid in seen:
            return None, f"Segment necunoscut sau repetat: {sid}."
        if not all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in (a, b)):
            return None, "start_sec și end_sec trebuie să fie numere."
        a, b = round(float(a), 2), round(float(b), 2)
        if not videos.SEG_MIN - 0.01 <= b - a <= videos.SEG_MAX + 0.01:
            return None, "Fiecare segment trebuie să aibă între 5 și 15 secunde."
        if a < 0 or b > dur + 0.01:
            return None, "Segmentul trebuie să fie în interiorul video-ului."
        seen.add(sid)
        out.append((sid, a, min(b, round(dur, 2))))
    return out, None


@app.put("/api/tracks/{tid}/video/segments")
async def set_segments(tid: str, request: Request):
    t = store.load(tid, "track.json") if TRACK_ID.match(tid) else None
    if not t:
        return err(404, "NOT_FOUND", "Track inexistent.")
    feats = store.load(tid, "video.json")
    if not t.get("video") or not feats:
        return err(409, "NOT_READY", "Piesa nu are încă un video încărcat.")
    raw = await request.body()
    try:
        body = json.loads(raw) if raw.strip() else None
    except ValueError:
        return err(400, "BAD_VIDEO", "Cerere invalidă: corpul nu e JSON valid.")
    items, msg = _parse_segments(body, t["video"])
    if msg:
        return err(400, "BAD_VIDEO", msg)
    by_id = {s["segment_id"]: s for s in t["video"]["segments"]}
    for sid, a, b in items:  # edit in place: ids and the v1, v2, v3 order never change
        by_id[sid].update(start_sec=a, end_sec=b, **videos.score_segment(feats, a, b))
    store.save(tid, "track.json", t)
    return store.with_urls(t)
# --- end block B ---


# --- v2 block C: scoring model (agent C) ---
@app.get("/api/model")
def get_model():
    return _todo()


@app.post("/api/model")
async def upload_model(file: UploadFile | None = File(None), sample: str = Form("")):
    return _todo()


@app.delete("/api/model")
def reset_model():
    return _todo()


@app.post("/api/tracks/{tid}/rescore")
def rescore(tid: str):
    return _todo()
# --- end block C ---
