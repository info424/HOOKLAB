"""In-memory jobs: render, score and caption the variants of a track. Follows the handoff.

Deviations from the handoff (bug fixes / gaps):
- One failed render no longer kills the whole job: successful variants are kept. The job ends `done`
  if at least one variant succeeded (total/done are then set to the number of variants that exist),
  else `failed` with "PIPELINE_FAILED: ...". Any other exception also ends in `failed`.
- One running job per track: a second start for the same track returns the running job instead of
  launching a second render that would overwrite the same {hook_id}-{style}.mp4 files.
- Starting a job deletes the track's old results.json, and `running(tid)` lets the results route
  answer 409 while a job runs, so old results are never served as fresh.
- Job state is read and written under LOCK; `get()` returns a snapshot.
- variants/scoring/captions are imported lazily (`_pipeline`) so the module loads even before they
  exist and tests can swap in fakes.
- Demo track: results come from the cache; if the cache has no results.json, `start` raises
  DemoNotCached (the route turns it into a contract error) instead of crashing.
"""
import copy
import logging
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

from . import store

log = logging.getLogger("hooklab.jobs")

POOL = ThreadPoolExecutor(max_workers=3)  # 3 renders in parallel; raise to 4 if the machine copes
SCORER = ThreadPoolExecutor(max_workers=2)  # v2: caption scoring (one LLM call) runs beside the renders
STYLES = ("punch", "pov", "lyric")
JOBS: dict[str, dict] = {}
ACTIVE: dict[str, str] = {}  # track_id -> job_id of the queued/running job
LOCK = threading.Lock()


class DemoNotCached(Exception):
    pass


def _pipeline():
    from . import captions, scoring, variants
    return variants, scoring, captions


def sort_key(track):
    """Ranking used for results: score, then the stronger hook, then style order (punch > pov > lyric)."""
    rank = {h["hook_id"]: i for i, h in enumerate(track["hooks"])}
    return lambda v: (-v["score"], rank.get(v["hook_id"], 99),
                      STYLES.index(v["style"]) if v.get("style") in STYLES else 99)


def score_texts(captions_mod, items):
    """v2: rubric fractions for every caption in one batch. Never raises: if the scorer is missing or
    fails, every caption gets the deterministic rules score, so generation always finishes."""
    try:
        out = captions_mod.score_captions(items)
        if isinstance(out, list) and len(out) == len(items):
            return out
    except Exception:
        log.exception("caption scoring failed, using rules")
    from . import captions as real   # the module under test may be a fake without score_captions
    return [real._rules(it["caption"], it.get("hook")) for it in items]


def get(jid):
    with LOCK:
        j = JOBS.get(jid)
        return copy.deepcopy(j) if j else None


def running(tid):
    with LOCK:
        return tid in ACTIVE


def _new_id():
    while True:
        jid = "j_" + uuid.uuid4().hex[:6]
        if jid not in JOBS:
            return jid


def start(track, hook_ids):
    tid = track["track_id"]
    if tid == "demo":
        # demo is shared by every visitor: each "generate" starts from the frozen cache, so one visitor's
        # caption edit or rescore never becomes the next visitor's demo (restart does the same).
        with store.WRITE_LOCK:
            store.install_demo()
        r = store.load("demo", "results.json")
        if not r or not r.get("variants"):
            raise DemoNotCached()
        r = store.with_urls(r)
        with LOCK:
            jid = _new_id()
            JOBS[jid] = {"job_id": jid, "track_id": "demo", "status": "done", "progress": 1.0,
                         "done": len(r["variants"]), "total": len(r["variants"]),
                         "variants": r["variants"], "error": None}
            return copy.deepcopy(JOBS[jid])
    with LOCK:
        if tid in ACTIVE:  # same track already rendering: hand back that job
            return copy.deepcopy(JOBS[ACTIVE[tid]])
        jid = _new_id()
        JOBS[jid] = {"job_id": jid, "track_id": tid, "status": "queued", "progress": 0.0,
                     "done": 0, "total": len(hook_ids) * len(STYLES), "variants": [], "error": None}
        ACTIVE[tid] = jid
        (store.DATA / tid / "results.json").unlink(missing_ok=True)  # never serve stale results
        snapshot = copy.deepcopy(JOBS[jid])
    threading.Thread(target=_run, args=(jid, track, hook_ids), daemon=True).start()
    return snapshot


def _finish(jid, status, error=None):
    with LOCK:
        job = JOBS[jid]
        job["status"], job["error"] = status, error
        if status == "done":  # keep done == total and progress == 1 even if some variants failed
            job["total"] = job["done"] = len(job["variants"])
            job["progress"] = 1.0
        ACTIVE.pop(job["track_id"], None)


def _video_pairs(track, d):
    """v2: hook_id -> its video segment (+ "proxy" path). Index pairing: segments[i] (always ordered
    v1, v2, v3) goes with track["hooks"][i] (h1, h2, h3). Empty without a video or if the proxy is gone."""
    video = track.get("video") or {}
    segs = video.get("segments") or []
    proxy = d / str(video.get("video_url", "")).rsplit("/", 1)[-1] if video else None
    if not segs or proxy is None or not proxy.is_file():
        if video:
            log.warning("track %s has a video but its proxy is missing: clips use b-roll", track["track_id"])
        return {}
    return {h["hook_id"]: {**s, "proxy": proxy} for h, s in zip(track["hooks"], segs)}


def _run(jid, track, hook_ids):
    t0 = time.time()
    tid = track["track_id"]
    with LOCK:
        job = JOBS[jid]
        job["status"] = "running"
    try:
        variants, scoring, captions = _pipeline()
        texts = {(c["hook_id"], c["style"]): c for c in captions.make(track, hook_ids)}
        d = store.track_dir(tid)
        hooks = [h for h in track["hooks"] if h["hook_id"] in hook_ids]
        by_id = {h["hook_id"]: h for h in hooks}
        keys = [k for k in texts if k[0] in by_id]
        # v2: score all captions in one call while the renders run; one() waits for it after its render
        scored = SCORER.submit(score_texts, captions,
                               [{"caption": texts[k]["caption"], "hook": by_id[k[0]]} for k in keys])
        pair = _video_pairs(track, d)

        def one(hook, style):
            from . import captions as cap_rules
            c = texts[(hook["hook_id"], style)]
            seg = pair.get(hook["hook_id"])  # v2: user's video segment paired with this hook, if any
            rkw = {"footage": (str(seg["proxy"]), seg["start_sec"], seg["end_sec"])} if seg else {}
            skw = {"video_score": seg["score"]} if seg else {}
            path, n_cuts, length = variants.render(d, hook, track["beats"], style, c["caption"], **rkw)
            fracs, why, source = dict(zip(keys, scored.result()))[(hook["hook_id"], style)]
            analysis, cap_total = cap_rules.analysis(fracs, why, source, edited=False)
            total, br, reason = scoring.score(hook, n_cuts, length, c["caption"], caption_points=cap_total, **skw)
            v = {"variant_id": f"{hook['hook_id']}-{style}", "hook_id": hook["hook_id"], "style": style,
                 "video_url": f"/media/{tid}/{path.name}",
                 "thumb_url": f"/media/{tid}/{path.with_suffix('.jpg').name}",
                 "duration_sec": round(float(length), 2), "caption": c["caption"], "post_text": c["post_text"],
                 "hashtags": [h.lstrip("#") for h in c["hashtags"]][:5], "score": total,
                 "score_breakdown": br, "reason": reason, "caption_analysis": analysis,
                 # v2: internal facts for re-scoring without re-rendering (stripped by store.with_urls).
                 "facts": {"n_cuts": int(n_cuts), "length": round(float(length), 2), "hook_offset": 0.0,
                           "hook_score": int(hook.get("score", 0) or 0),
                           "caption_fracs": fracs, "caption_source": source}}
            if seg:
                v["video_segment_id"] = seg["segment_id"]
                v["facts"]["video_score"] = int(seg["score"])
            with LOCK:
                job["variants"].append(store.with_urls(v))
                job["done"] += 1
                job["progress"] = round(job["done"] / job["total"], 2)
            return v

        futs = [POOL.submit(one, h, s) for h in hooks for s in STYLES]
        vs, errors = [], []
        for f in futs:
            try:
                vs.append(f.result())
            except Exception as e:  # one bad render must not sink the other variants
                log.exception("variant failed in job %s", jid)
                errors.append(e)
        if not vs:
            raise RuntimeError(errors[0] if errors else "nicio variantă generată")
        # ties: the stronger hook wins, then style order (punch > pov > lyric)
        vs.sort(key=sort_key(track))
        res = {"track_id": tid, "winner_variant_id": vs[0]["variant_id"], "variants": vs,
               "summary": {"variants_generated": len(vs), "best_score": vs[0]["score"],
                           "avg_score": round(sum(v["score"] for v in vs) / len(vs)),
                           "generation_sec": round(time.time() - t0, 1),
                           "manual_hours_saved": round(len(vs) * 40 / 60, 1)},
               "explanation": scoring.explain(vs[0], vs[1:])}
        store.save(tid, "results.json", res)
        _finish(jid, "done")
    except Exception as e:
        log.exception("job %s failed", jid)
        _finish(jid, "failed", f"PIPELINE_FAILED: {e}")
