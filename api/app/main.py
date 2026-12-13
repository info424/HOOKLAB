"""HOOKLAB API. Routes are added step by step; see CONTRACT.md for the full surface."""
import json
import logging
import math
import os
import re
import shutil
import subprocess
import threading
import time
import uuid
from pathlib import Path

import soundfile as sf

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import captions, hooks, jobs, model, rubric, scoring, store, variants, videos, wrapped

app = FastAPI(title="HOOKLAB")
store.install_demo()  # cache/demo -> data/demo on startup


class MediaFiles(StaticFiles):
    """/media serves only media files from data/: never track.json (notes), results.json (facts),
    model.json, video.json or raw uploads."""
    ALLOWED = (".mp4", ".mp3", ".jpg")

    async def get_response(self, path, scope):
        if not path.lower().endswith(self.ALLOWED) or os.path.basename(path).startswith("."):
            raise StarletteHTTPException(status_code=404)
        return await super().get_response(path, scope)


app.mount("/media", MediaFiles(directory=store.DATA), name="media")


# Reject oversized uploads by Content-Length before Starlette spools the whole body to disk.
UPLOAD_LIMITS = ((re.compile(r"^/api/tracks/[^/]+/video$"), 100 * 1024 * 1024, "Video-ul are peste 100 MB."),
                 (re.compile(r"^/api/tracks$"), 20 * 1024 * 1024, "Fișierul are peste 20 MB."),
                 (re.compile(r"^/api/model$"), 1024 * 1024, "Fișierul CSV are peste 1 MB."))


@app.middleware("http")
async def upload_size_limit(request: Request, call_next):
    if request.method == "POST":
        for pattern, limit, msg in UPLOAD_LIMITS:
            if pattern.match(request.url.path):
                try:
                    n = int(request.headers.get("content-length", "0"))
                except ValueError:
                    n = 0
                if n > limit + 64 * 1024:   # multipart overhead
                    return err(413, "TOO_LARGE", msg)
                break
    return await call_next(request)


# Added last = outermost, so every response (including the 413 above) carries the CORS headers and the
# browser can read the Romanian error message.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip()],
    allow_origin_regex=os.getenv("CORS_ORIGIN_REGEX", r"^https://hooklab(-[a-z0-9-]+)?\.vercel\.app$"),
    allow_methods=["*"],
    allow_headers=["*"],
)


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
        # in a worker thread: the demo reset takes store.WRITE_LOCK, which a caption edit may hold for seconds
        return await run_in_threadpool(jobs.start, t, hook_ids)  # "demo" -> a job already "done", from the cache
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
EDIT_SCORE_TIMEOUT = 6.0  # s; the edit holds _EDIT_LOCK, so a slow LLM must not freeze edits for 20 s
_EDIT_LOCK = store.WRITE_LOCK  # one writer at a time: renders overwrite files and results.json


def _ensure_wav(d):
    """variants.render reads track.wav; the frozen demo ships only audio.mp3, so rebuild it once."""
    wav = d / "track.wav"
    if not wav.exists() and (d / "audio.mp3").exists():
        subprocess.run(["ffmpeg", "-y", "-nostdin", "-loglevel", "error", "-i", str(d / "audio.mp3"),
                        "-ac", "1", "-ar", "22050", str(wav)], check=True, capture_output=True, timeout=60)
    return wav.exists()


def _rerender(d, hook, beats, style, caption, footage=None):
    """Render into a temp folder, then swap the files in, so a failed render keeps the old clip intact.
    Returns (video_name, n_cuts, length) or None if the clip could not be re-rendered."""
    if not beats or not hook or not _ensure_wav(d):
        return None
    tmp = d / f".edit-{uuid.uuid4().hex[:6]}"
    tmp.mkdir()
    try:
        (tmp / "track.wav").symlink_to(d / "track.wav")
        path, n_cuts, length = variants.render(tmp, hook, beats, style, caption,
                                               **({"footage": footage} if footage else {}))
        os.replace(path, d / path.name)
        os.replace(path.with_suffix(".jpg"), d / path.with_suffix(".jpg").name)
        return path.name, int(n_cuts), float(length)
    except Exception:
        logging.getLogger("hooklab.main").exception("caption edit: re-render failed")
        return None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _prescore(tid, vid, caption):
    """Score the captions the edit will need BEFORE taking the lock (the LLM call can take up to
    EDIT_SCORE_TIMEOUT), so the lock only covers the render and the write. Keyed by (text, hook label)."""
    track, res = store.load(tid, "track.json"), store.load(tid, "results.json")
    if not track or not res or not res.get("variants"):
        return {}
    hooks_by_id = {h["hook_id"]: h for h in track.get("hooks") or []}
    items = [{"caption": caption if x.get("variant_id") == vid else x.get("caption", ""),
              "hook": hooks_by_id.get(x.get("hook_id"))}
             for x in res["variants"] if x.get("variant_id") == vid or not x.get("caption_analysis")]
    scored = captions.score_captions(items, timeout=EDIT_SCORE_TIMEOUT)
    return {(it["caption"], (it["hook"] or {}).get("label")): sc for it, sc in zip(items, scored)}


def _edit(tid, vid, caption):
    """Blocking part of the caption edit (scoring call + ffmpeg). Returns Results or an error response."""
    pre = _prescore(tid, vid, caption)
    with _EDIT_LOCK:
        track = store.load(tid, "track.json")
        res = store.load(tid, "results.json")
        if jobs.running(tid) or not res or not res.get("variants"):
            return err(409, "NOT_READY", "Variantele nu sunt gata.")
        vs = res["variants"]
        v = next((x for x in vs if x.get("variant_id") == vid), None)
        if v is None:
            return err(404, "NOT_FOUND", "Variantă inexistentă.")
        hooks_by_id = {h["hook_id"]: h for h in track.get("hooks") or []}
        hook = hooks_by_id.get(v.get("hook_id"))
        # Score the edited caption, plus any older variant that has no rubric yet (frozen demo from v1),
        # so every caption in the list is on the same 20-point rubric. One batch, one LLM call at most.
        todo = [v] + [x for x in vs if x is not v and not x.get("caption_analysis")]
        def _scored(x):   # pre-scored outside the lock; anything new since then gets the fast rules score
            text, hook_x = (caption if x is v else x.get("caption", "")), hooks_by_id.get(x.get("hook_id"))
            return pre.get((text, (hook_x or {}).get("label"))) or captions._rules(text, hook_x)
        scored = [_scored(x) for x in todo]
        for x, (fracs, why, source) in zip(todo, scored):
            ca, cap_total = captions.analysis(fracs, why, source, edited=x is v or bool(
                (x.get("caption_analysis") or {}).get("edited")))
            facts = x.setdefault("facts", {})
            facts.update({"caption_fracs": fracs, "caption_source": source})
            x["caption_analysis"] = ca
            if x is not v:   # caption unchanged: only the caption part moves, other parts stay as stored
                br = dict(x["score_breakdown"], caption=cap_total)
                x["score_breakdown"], x["score"] = br, sum(br.values())
                continue
            x["caption"] = caption
            facts.setdefault("hook_offset", 0.0)
            if hook:
                facts["hook_score"] = int(hook.get("score", 0) or 0)
            # v2 B: a clip made from the user's video is re-rendered from its paired segment (current bounds)
            seg = jobs._video_pairs(track, store.track_dir(tid)).get(x.get("hook_id")) if x.get("video_segment_id") else None
            footage = (str(seg["proxy"]), seg["start_sec"], seg["end_sec"]) if seg else None
            if seg:
                facts["video_score"] = int(seg["score"])
            done = _rerender(store.track_dir(tid), hook, track.get("beats"), x.get("style"), caption, footage)
            if done:
                name, n_cuts, length = done
                facts.update({"n_cuts": n_cuts, "length": round(length, 2)})
                bust = f"?v={int(time.time() * 1000)}"   # same file name: make browsers reload it
                x["video_url"] = f"/media/{tid}/{name}{bust}"
                x["thumb_url"] = f"/media/{tid}/{Path(name).with_suffix('.jpg').name}{bust}"
                x["duration_sec"] = round(length, 2)
            if done or ("n_cuts" in facts and "length" in facts):
                total, br, reason = scoring.score(  # default bands; an adapted model is applied below
                    hook or {"score": facts.get("hook_score", 0)}, facts["n_cuts"], facts["length"], caption,
                    facts["hook_offset"], caption_points=cap_total, model=None,
                    video_score=facts.get("video_score"))
            else:   # no facts and no render: keep the stored parts, swap only the caption part
                br = dict(x["score_breakdown"], caption=cap_total)
                total, reason = sum(br.values()), x.get("reason", "")
            if not done:
                reason = (reason + " Clipul nu a putut fi re-randat: video-ul arată încă textul vechi.").strip()
            x["score"], x["score_breakdown"], x["reason"] = total, br, reason
        # Results already re-scored under an adapted model (explicit /rescore earlier) stay on it after an edit,
        # so the edited variant is not compared on a different scale. Never applied implicitly otherwise.
        if (res.get("model") or {}).get("kind") == "adapted":
            _apply_active_model(res, track, snapshot=True)
        else:   # default model: refresh the delta baseline so no stale "+N vs implicit" stays (fix 9)
            for x in vs:
                if "score_default" in x:
                    x["score_default"] = x["score"]
        vs.sort(key=jobs.sort_key(track))
        res["winner_variant_id"] = vs[0]["variant_id"]
        res["explanation"] = scoring.explain(vs[0], vs[1:])
        summary = res.setdefault("summary", {})
        summary["best_score"] = vs[0]["score"]
        summary["avg_score"] = round(sum(x["score"] for x in vs) / len(vs))
        store.save(tid, "results.json", res)   # data/<tid>/ only; cache/demo is never written
        return store.with_urls(res)


@app.patch("/api/tracks/{tid}/variants/{vid}")
async def edit_caption(tid: str, vid: str, request: Request):
    if not TRACK_ID.match(tid) or not store.load(tid, "track.json"):
        return err(404, "NOT_FOUND", "Track inexistent.")
    bad = err(400, "PIPELINE_FAILED", "Textul trebuie să aibă între 1 și 120 de caractere.")
    try:
        body = json.loads(await request.body() or b"null")
    except ValueError:
        return bad
    raw = body.get("caption") if isinstance(body, dict) else None
    if not isinstance(raw, str):
        return bad
    caption = captions.clean_user_caption(raw)
    if not caption or len(caption) > captions.MAX_USER_CAPTION:
        return bad
    if jobs.running(tid):
        return err(409, "NOT_READY", "Variantele se generează încă.")
    return await run_in_threadpool(_edit, tid, vid, caption)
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
    if tid == "demo":   # shared by every visitor: its video is fixed (frozen in cache/demo)
        return err(400, "BAD_VIDEO", "Piesa demo are deja video-ul ei. Încarcă propria piesă ca să adaugi un video.")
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
        if not isinstance(sid, str) or sid not in known or sid in seen:
            return None, f"Segment necunoscut sau repetat: {sid}."
        try:
            ok = all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(float(x)) for x in (a, b))
        except (OverflowError, ValueError):
            ok = False
        if not ok:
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
    return await run_in_threadpool(_set_segments, tid, t, feats, items)


def _set_segments(tid, t, feats, items):
    """Blocking part (takes store.WRITE_LOCK): runs in a worker thread, never on the event loop."""
    with store.WRITE_LOCK:
        if tid != "demo":
            t = store.load(tid, "track.json")   # re-read under the lock
        by_id = {s["segment_id"]: s for s in t["video"]["segments"]}
        for sid, a, b in items:  # edit in place: ids and the v1, v2, v3 order never change
            by_id[sid].update(start_sec=a, end_sec=b, **videos.score_segment(feats, a, b))
        if tid != "demo":   # demo is shared by every visitor: answer with the re-score, never save it
            store.save(tid, "track.json", t)
    return store.with_urls(t)
# --- end block B ---


# --- v2 block C: scoring model (agent C) ---
# The model is global state on a public demo backend: it is NEVER applied implicitly. GET results, jobs
# and everything else keep default scoring; only POST /api/tracks/{tid}/rescore applies the active model.
SAMPLE_CSV = store.ROOT / "assets" / "sample" / "hooklab-sample.csv"


@app.get("/api/model")
def get_model():
    return model.load_model()[1]


@app.post("/api/model")
async def upload_model(file: UploadFile | None = File(None), sample: str = Form("")):
    is_sample = sample.strip() == "1" and file is None
    if is_sample:
        raw = SAMPLE_CSV.read_bytes()
    elif file is not None:
        raw = await file.read(model.MAX_BYTES + 1)  # never read more than the limit
        if len(raw) > model.MAX_BYTES:
            return err(413, "TOO_LARGE", "Fișierul CSV are peste 1 MB.")
    else:
        return err(400, "BAD_CSV", "Trimite un fișier CSV sau alege datele exemplu.")
    try:
        params, info = model.fit(model.parse_csv(raw), sample=is_sample)
    except model.CsvTooLarge as e:
        return err(413, "TOO_LARGE", str(e))
    except model.CsvError as e:
        return err(400, "BAD_CSV", str(e))
    model.save_model(params, info)
    return info


@app.delete("/api/model")
def reset_model():
    return model.reset_model()[1]


def _facts(v, track):
    """Stored re-score inputs, or derived ones for results frozen before v2 (no `facts`)."""
    f = v.get("facts") or {}
    if "n_cuts" in f and "length" in f:
        return f
    hook = next((h for h in track.get("hooks", []) if h["hook_id"] == v.get("hook_id")), {})
    length = float(v.get("duration_sec") or 0)
    style = variants.STYLES.get(v.get("style"))
    if track.get("beats") and hook and style and length > 0:  # same grid the renderer used
        n_cuts = len(variants.cut_points(track["beats"], hook["start_sec"], length, style["every"])) - 1
    else:  # no beats: assume a density inside the default band (1 cut per second)
        n_cuts = max(1, round(length))
    derived = {"n_cuts": int(n_cuts), "length": round(length, 2), "hook_offset": 0.0,
               "hook_score": int(hook.get("score", 0) or 0)}
    return {**derived, **f}  # stored facts (caption_fracs, video_score, ...) win over derived ones


def _rescore_variant(v, f, params):
    cap_part = v.get("score_breakdown", {}).get("caption", 0)
    criteria = None
    if f.get("caption_fracs"):
        criteria, cap_part = rubric.apply(f["caption_fracs"], params["caption_weights"])
    total, br, reason = scoring.score({"score": f.get("hook_score", 0)}, f["n_cuts"], f["length"],
                                      v.get("caption", ""), f.get("hook_offset", 0.0),
                                      caption_points=cap_part, model=params, video_score=f.get("video_score"))
    return total, br, reason, criteria


def _apply_active_model(r, t, snapshot=False):
    """Re-score every variant in r (in place); sets score_default, r["model"] and r["model_params"].
    snapshot=True re-uses the params stored at the last explicit rescore (caption edit), so another
    visitor's DELETE or CSV upload in between never flips this track's scores."""
    if snapshot and isinstance(r.get("model_params"), dict) and r.get("model"):
        params, info = r["model_params"], r["model"]
    else:
        params, info = model.load_model()
    base = model.default_params()
    for v in r["variants"]:
        f = v["facts"] = _facts(v, t)
        v["score_default"] = _rescore_variant(v, f, base)[0]
        v["score"], v["score_breakdown"], v["reason"], criteria = _rescore_variant(v, f, params)
        if criteria is not None and isinstance(v.get("caption_analysis"), dict):
            v["caption_analysis"]["criteria"] = criteria  # source / edited / reason stay
    r["model"], r["model_params"] = info, params


@app.post("/api/tracks/{tid}/rescore")
def rescore(tid: str):
    t = store.load(tid, "track.json") if TRACK_ID.match(tid) else None
    if not t:
        return err(404, "NOT_FOUND", "Track inexistent.")
    with store.WRITE_LOCK:
        return _rescore_locked(tid, t)


def _rescore_locked(tid, t):
    r = None if jobs.running(tid) else store.load(tid, "results.json")
    if not r or not r.get("variants"):
        return err(409, "NOT_READY", "Variantele nu sunt gata.")
    _apply_active_model(r, t)
    rank = {h["hook_id"]: i for i, h in enumerate(t["hooks"])}
    vs = r["variants"]
    vs.sort(key=lambda v: (-v["score"], rank.get(v.get("hook_id"), 99),
                           jobs.STYLES.index(v["style"]) if v.get("style") in jobs.STYLES else 99))
    r["winner_variant_id"] = vs[0]["variant_id"]
    r["explanation"] = scoring.explain(vs[0], vs[1:])
    r.setdefault("summary", {}).update(best_score=vs[0]["score"],
                                       avg_score=round(sum(v["score"] for v in vs) / len(vs)))
    store.save(tid, "results.json", r)  # data/<tid> only; cache/demo is never written
    return store.with_urls(r)
# --- end block C ---


# --- v2 block T: hidden AI test (key A in the web app) ---
# Lets the team check the Gemini connection without touching a track: one live scoring call, never cached,
# shown next to the rules score for the same text. Public like every route, so live calls are spaced out.
AI_TEST_MIN_GAP = 5.0   # seconds between live LLM calls (the free tier is small)
AI_TEST_CAPTION = "Când intră refrenul la 3 dimineața"
_AI_TEST = {"at": None, "last": None}
_AI_TEST_LOCK = threading.Lock()


def _ai_model(p):
    if p == "gemini":
        return os.environ.get("GEMINI_MODEL") or captions.GEMINI_DEFAULT_MODEL
    return captions.MODEL if p == "claude" else None


def _ai_side(fracs, reason, source):
    ca, total = captions.analysis(fracs, reason, source, edited=False)
    return {"points": total, "criteria": ca["criteria"], "reason": ca["reason"]}


def _mem_mb():
    """Memory of this container in MB, for the hidden diagnostics panel: the API process now, and the
    container's use / peak / limit from cgroup (Linux only; None where a value can't be read). A 1080p video
    upload got the whole API killed on a small Railway container, and nothing else showed how close it runs."""
    def read(*paths):
        for path in paths:
            try:
                raw = Path(path).read_text().strip()
                return None if raw == "max" else int(raw) // (1024 * 1024)
            except (OSError, ValueError):
                continue
        return None
    try:
        rss = int(Path("/proc/self/statm").read_text().split()[1]) * os.sysconf("SC_PAGE_SIZE") // (1024 * 1024)
    except (OSError, ValueError, IndexError):
        rss = None
    limit = read("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory/memory.limit_in_bytes")
    if limit is not None and limit > 1024 * 1024:   # "no limit" shows up as a huge number on cgroup v1
        limit = None
    return {"process": rss,
            "used": read("/sys/fs/cgroup/memory.current", "/sys/fs/cgroup/memory/memory.usage_in_bytes"),
            "peak": read("/sys/fs/cgroup/memory.peak", "/sys/fs/cgroup/memory/memory.max_usage_in_bytes"),
            "limit": limit}


@app.get("/api/ai")
def ai_status():
    p = captions.provider()
    return {"provider": p, "model": _ai_model(p),
            "scoring": "ai" if p == "gemini" else "rules",   # only Gemini scores captions; the rest use rules
            "last": _AI_TEST["last"], "mem_mb": _mem_mb()}


def _ai_test(caption):
    p = captions.provider()
    hook = {"label": "Refren"}
    out = {"ok": False, "provider": p, "model": _ai_model(p), "caption": caption, "latency_ms": None,
           "ai": None, "rules": _ai_side(*captions._rules(caption, hook)), "message": ""}
    if p != "gemini":
        out["message"] = "Serverul nu are o cheie Gemini: scorul textului vine din reguli."
        return out
    with _AI_TEST_LOCK:
        now = time.monotonic()
        if _AI_TEST["at"] is not None and now - _AI_TEST["at"] < AI_TEST_MIN_GAP:
            return err(409, "NOT_READY", "Așteaptă câteva secunde între două teste.")
        _AI_TEST["at"] = now
    captions.LAST_GEMINI["status"] = None
    t0 = time.monotonic()
    try:
        got = captions._gemini_scores([(caption, hook)], timeout=EDIT_SCORE_TIMEOUT)
        why = captions.LAST_GEMINI["status"] or "răspuns gol"
    except Exception as e:   # timeout, DNS, bad JSON: the test reports it, it never raises
        got, why = {}, type(e).__name__
    out["latency_ms"] = int(round((time.monotonic() - t0) * 1000))
    if 0 in got:
        fracs, reason = got[0]
        out.update(ok=True, ai=_ai_side(fracs, reason, "ai"), message="Gemini a răspuns.")
    else:
        if why == "ok":
            why = "răspuns fără scor valid"
        out["message"] = f"Gemini nu a dat un scor ({why}). Aplicația folosește regulile în acest caz."
    _AI_TEST["last"] = {"ok": out["ok"], "latency_ms": out["latency_ms"], "message": out["message"]}
    return out


@app.post("/api/ai/test")
async def ai_test(request: Request):
    bad = err(400, "PIPELINE_FAILED", "Textul trebuie să aibă între 1 și 120 de caractere.")
    try:
        body = json.loads(await request.body() or b"{}")
    except (ValueError, RecursionError):
        return bad
    raw = body.get("caption", AI_TEST_CAPTION) if isinstance(body, dict) else None
    if not isinstance(raw, str):
        return bad
    caption = captions.clean_user_caption(raw)
    if not caption or len(caption) > captions.MAX_USER_CAPTION:
        return bad
    return await run_in_threadpool(_ai_test, caption)
# --- end block T ---


# --- Wrapped block ---
# Beach Please Wrapped (CONTRACT.md "Beach Please Wrapped"). Request bodies and nicknames are never logged.
store.install_wrapped_personas()  # cache/wrapped_personas -> data/wrapped_personas (load-protection videos)


@app.get("/api/wrapped/lineup")
def wrapped_lineup():
    return wrapped.lineup()


@app.post("/api/wrapped", status_code=202)
async def create_wrapped(request: Request):
    try:
        body = json.loads(await request.body() or b"null")
    except (ValueError, UnicodeDecodeError, RecursionError):
        body = None
    req, msg = await run_in_threadpool(wrapped.validate, body)
    if msg:
        return err(400, "BAD_INPUT", msg)
    return await run_in_threadpool(jobs.start_wrapped, req)


@app.get("/api/wrapped/{wid}")
def get_wrapped(wid: str):
    if not wrapped.WRAPPED_ID.match(wid):
        return err(404, "NOT_FOUND", "Wrapped inexistent.")
    doc = store.load(wid, "wrapped.json")
    if doc:
        return store.with_urls(doc)
    if jobs.wrapped_running(wid):
        return err(409, "NOT_READY", "Wrapped-ul nu este gata încă.")
    return err(404, "NOT_FOUND", "Wrapped inexistent.")
# --- end Wrapped block ---
