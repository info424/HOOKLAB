"""HOOKLAB API. Routes are added step by step; see CONTRACT.md for the full surface."""
import json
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

from . import hooks, jobs, store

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
@app.post("/api/tracks/{tid}/video")
async def upload_video(tid: str, file: UploadFile = File(...), rights: str = Form("")):
    return _todo()


@app.put("/api/tracks/{tid}/video/segments")
async def set_segments(tid: str, request: Request):
    return _todo()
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
