"""User video: analysis, proposed segments and segment scores (v2, part 2 of the plan).

One ffmpeg pass decodes the upload once and writes three outputs:
- 160x224 grayscale frames at 4 fps, piped as raw bytes into numpy (the features),
- a small H.264 proxy (+faststart, no audio) used for playback and for rendering clips,
- a filmstrip sprite (FILMSTRIP_FRAMES frames side by side, 90 px high).

Features are kept per second (motion, scene cuts, sharpness, brightness) in video.json, so scoring a
region the user drags is a pure array slice (score_segment), which is instant.

Segment score 0-100 = motion 35 + visual change 25 + quality (sharpness and exposure) 20 + opening
strength (first 2 s) 20. The weights and thresholds are ours (no source ranks which visual signal
predicts engagement); they are an explainable heuristic, not a prediction.

The video's own audio track is not analysed: no part of the segment score uses it, so it would only
cost time.
"""
import json
import math
import subprocess
import uuid
from pathlib import Path

import numpy as np

RATE = 4                     # analysis frames per second
FW, FH = 160, 224            # analysis frame size (aspect does not matter for these features)
MIN_SEC, MAX_SEC = 5.0, 180.0
SEG_MIN, SEG_MAX = 5.0, 15.0
ACTIVITY_POINTS = 400
FILMSTRIP_FRAMES = 20
FILMSTRIP_H = 90
PROBE_TIMEOUT = 20
FFMPEG_TIMEOUT = 150
MAX = {"motion": 35, "change": 25, "quality": 20, "opening": 20}

# Calibration (on the team's b-roll): mean absolute frame difference on a 0-1 scale at 4 fps.
MOTION_FLOOR = 0.03          # a video whose busiest seconds move less than this counts as calm overall
CUT_ABS = 0.08               # a frame difference above this AND well above the ones before is a cut
CUT_RATIO = 2.0
CUT_RATE_FULL = 0.25         # one cut every 4 s = full cut points
SHARP_LO, SHARP_HI = 1.5, 3.0  # log10 of Laplacian variance: blurry .. crisp

LABELS = {
    "motion": ("Mișcare intensă", "Multă mișcare în cadru, ține privirea pe ecran."),
    "change": ("Schimbări rapide", "Cadrele se schimbă des, ritmul vizual e alert."),
    "quality": ("Cadru clar", "Imagine clară și bine expusă, ușor de urmărit."),
    "opening": ("Început puternic", "Pornește în forță din primele două secunde."),
    "calm": ("Segment calm", "Puțină mișcare: potrivit pentru un moment liniștit."),
}


class BadVideo(Exception):
    """Message is Romanian and goes to the user as is."""


def probe(path):
    """Duration (s) of a readable video, or BadVideo."""
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,duration",
                            "-of", "json", str(path)], capture_output=True, text=True, timeout=PROBE_TIMEOUT)
        info = json.loads(r.stdout or "{}")
    except (subprocess.TimeoutExpired, ValueError):
        raise BadVideo("Nu pot citi fișierul video.")
    streams = info.get("streams") or []
    if r.returncode != 0 or not (streams or info.get("format")):
        raise BadVideo("Nu pot citi fișierul video.")
    video = [s for s in streams if s.get("codec_type") == "video"]
    if not video:
        raise BadVideo("Fișierul nu conține o pistă video.")
    try:
        dur = float((info.get("format") or {}).get("duration") or video[0].get("duration") or 0)
    except ValueError:
        dur = 0.0
    if not dur or not math.isfinite(dur):
        raise BadVideo("Nu pot afla durata video-ului.")
    if dur < MIN_SEC:
        raise BadVideo("Video-ul e prea scurt: are nevoie de cel puțin 5 secunde.")
    if dur > MAX_SEC:
        raise BadVideo("Video-ul e prea lung: maximum 180 de secunde (3 minute).")
    return dur


def _laplacian_var(f):
    lap = (f[:-2, 1:-1] + f[2:, 1:-1] + f[1:-1, :-2] + f[1:-1, 2:] - 4 * f[1:-1, 1:-1])
    return float(lap.var())


def analyze_video(path, out_dir, proxy_short=720, crf=28):
    """Analyse `path`, write the proxy, filmstrip and video.json into out_dir. Returns the features.

    proxy_short: the proxy's short side in px (720 live; the frozen demo uses a smaller one).
    Files get a random token in their name so a re-upload never hits a stale browser cache.
    Outputs are written under temporary names and only renamed on success.
    """
    out_dir = Path(out_dir)
    dur = probe(path)
    token = uuid.uuid4().hex[:6]
    proxy, strip = f"video-{token}.mp4", f"filmstrip-{token}.jpg"
    tmp_proxy, tmp_strip = out_dir / f".tmp-{proxy}", out_dir / f".tmp-{strip}"
    short = int(proxy_short) // 2 * 2
    graph = (f"[0:v]split=3[a][b][c];"
             f"[a]fps={RATE},scale={FW}:{FH},format=gray[g];"
             f"[b]fps=30,scale='if(gt(iw,ih),-2,{short})':'if(gt(iw,ih),{short},-2)',setsar=1,format=yuv420p[p];"
             f"[c]fps={FILMSTRIP_FRAMES}/{dur:.3f},scale=-2:{FILMSTRIP_H},tile={FILMSTRIP_FRAMES}x1[f]")
    cmd = ["ffmpeg", "-y", "-nostdin", "-loglevel", "error", "-i", str(path), "-filter_complex", graph,
           "-map", "[p]", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-g", "30",
           "-movflags", "+faststart", "-f", "mp4", str(tmp_proxy),
           "-map", "[f]", "-frames:v", "1", "-q:v", "4", "-f", "image2", str(tmp_strip),
           "-map", "[g]", "-f", "rawvideo", "-pix_fmt", "gray", "pipe:1"]
    try:
        try:
            r = subprocess.run(cmd, capture_output=True, timeout=FFMPEG_TIMEOUT)
        except subprocess.TimeoutExpired:
            raise BadVideo("Analiza video-ului a durat prea mult. Încearcă un clip mai scurt.")
        n = len(r.stdout) // (FW * FH)
        if r.returncode != 0 or n < 2 or not tmp_proxy.exists() or not tmp_strip.exists():
            raise BadVideo("Nu pot decoda video-ul. Încearcă un fișier mp4 sau mov.")
        frames = np.frombuffer(r.stdout[:n * FW * FH], dtype=np.uint8).reshape(n, FH, FW).astype(np.float32) / 255
        feats = _features(frames, dur)
        tmp_proxy.rename(out_dir / proxy)
        tmp_strip.rename(out_dir / strip)
    finally:
        tmp_proxy.unlink(missing_ok=True)
        tmp_strip.unlink(missing_ok=True)
    feats.update(proxy=proxy, filmstrip=strip, filmstrip_frames=FILMSTRIP_FRAMES)
    (out_dir / "video.json").write_text(json.dumps(feats), encoding="utf-8")
    return feats


def _features(frames, dur):
    n = len(frames)
    diff = np.zeros(n)
    diff[1:] = np.abs(frames[1:] - frames[:-1]).mean(axis=(1, 2))
    # scene cut = a spike: high in absolute terms, at least twice the median of the 4 differences before
    # it, and not within 0.5 s of the previous cut (fast motion right after a cut is not another cut)
    cut = np.zeros(n, dtype=bool)
    last = -10
    for i in range(2, n):                          # frame 1 may differ after a seek: never a cut
        before = float(np.median(diff[max(1, i - 4):i])) if i > 1 else 0.0
        if diff[i] > CUT_ABS and diff[i] > CUT_RATIO * max(before, 0.01) and i - last > 2:
            cut[i], last = True, i
    local = np.array([np.median(diff[max(1, i - 4):i]) if i > 1 else 0.0 for i in range(n)])
    motion = np.where(cut, local, diff)            # motion ignores the cut frames themselves
    sharp = np.array([_laplacian_var(f * 255) for f in frames])
    bright = frames.mean(axis=(1, 2))

    secs = max(1, math.ceil(n / RATE))
    per = lambda a, fn: [float(fn(a[s * RATE:(s + 1) * RATE])) if len(a[s * RATE:(s + 1) * RATE]) else 0.0
                         for s in range(secs)]
    motion[0] = motion[1] if n > 1 else 0.0          # frame 0 has no previous frame
    m_sec = per(motion, np.mean)
    c_sec = [int(x) for x in per(cut.astype(int), np.sum)]
    s_sec = per(sharp, np.mean)
    b_sec = per(bright, np.mean)

    act = motion + cut * 0.5
    t = np.arange(n) / RATE
    curve = np.interp(np.linspace(0, t[-1], ACTIVITY_POINTS), t, act)
    top = max(float(np.percentile(curve, 98)), 1e-6)
    activity = np.clip(curve / top, 0, 1)
    return {"version": 1, "duration_sec": round(float(dur), 2), "rate": 1,
            "motion": [round(x, 4) for x in m_sec], "cuts": c_sec,
            "sharpness": [round(x, 1) for x in s_sec], "brightness": [round(x, 4) for x in b_sec],
            "motion_norm": round(max(MOTION_FLOOR, float(np.percentile(m_sec, 90))), 4),
            "activity": [round(float(v), 3) for v in activity]}


def _clip01(x):
    return float(min(1.0, max(0.0, x)))


def _quality(sharp, bright):
    if not len(sharp):
        return 0.0
    s = _clip01((math.log10(max(float(np.mean(sharp)), 1.0)) - SHARP_LO) / (SHARP_HI - SHARP_LO))
    b = float(np.mean(bright))
    e = 1 - _clip01((abs(b - 0.5) - 0.15) / 0.35)      # 0.35..0.65 mean brightness = well exposed
    return 0.6 * s + 0.4 * e


def score_segment(features, start, end):
    """Score [start, end) from the per-second features. Pure, no I/O. Returns score, breakdown, label, reason."""
    m, c = features["motion"], features["cuts"]
    sh, br = features["sharpness"], features["brightness"]
    n = len(m)
    a = min(max(0, int(math.floor(start))), n - 1)
    b = min(n, max(a + 1, int(math.ceil(end))))
    M = max(features.get("motion_norm") or MOTION_FLOOR, 1e-6)
    ms, cs = np.array(m[a:b]), np.array(c[a:b])
    length = max(end - start, 1e-6)
    o = slice(a, min(b, a + 2))                         # opening = first 2 s
    bd = {
        "motion": round(MAX["motion"] * _clip01(ms.mean() / M)),
        "change": round(MAX["change"] * (0.7 * _clip01(cs.sum() / length / CUT_RATE_FULL)
                                         + 0.3 * _clip01(float(np.std(br[a:b])) / 0.08))),
        "quality": round(MAX["quality"] * _quality(sh[a:b], br[a:b])),
        "opening": round(MAX["opening"] * _clip01(0.6 * _clip01(np.mean(m[o]) / M)
                                                  + 0.25 * _quality(sh[o], br[o])
                                                  + 0.15 * (1 if sum(c[o]) else 0))),
    }
    bd = {k: int(min(MAX[k], max(0, v))) for k, v in bd.items()}
    total = sum(bd.values())
    if total < 40:
        key = "calm"
    else:
        # strongest part relative to its maximum; good quality alone is the least telling, so it yields ties
        key = max(MAX, key=lambda k: bd[k] / MAX[k] * (0.85 if k == "quality" else 1.0))
    label, reason = LABELS[key]
    return {"score": total, "breakdown": bd, "label": label, "reason": reason}


def _window(duration):
    """Proposed window length: about a third of the video, within 5-15 s, 10 s for longer videos."""
    return float(min(SEG_MAX, max(SEG_MIN, min(10.0, duration / 3))))


def pick_segments(features, duration):
    """Exactly 3 segments, 5-15 s each, inside the video, ordered v1, v2, v3 with v1 the best.
    Greedy top 3 without overlap (as hooks._pick); if the video is too short for that, overlap is allowed."""
    win = min(_window(duration), duration)
    last = max(0.0, duration - win)
    starts = sorted(set([round(float(s), 2) for s in np.arange(0, last + 1e-6, 0.5)] + [round(last, 2)]))
    scored = [(s, score_segment(features, s, s + win)) for s in starts]
    order = sorted(range(len(scored)), key=lambda i: (-scored[i][1]["score"], scored[i][0]))
    picked = []
    for i in order:
        if all(abs(scored[i][0] - scored[j][0]) >= win for j in picked):
            picked.append(i)
        if len(picked) == 3:
            break
    for i in order:                                     # fallback: best remaining windows, overlapping
        if len(picked) == 3:
            break
        if i not in picked:
            picked.append(i)
    while len(picked) < 3:                              # very short video: repeat the best window
        picked.append(order[0])
    picked.sort(key=lambda i: (-scored[i][1]["score"], scored[i][0]))
    out = []
    for k, i in enumerate(picked, 1):
        s, sc = scored[i]
        out.append({"segment_id": f"v{k}", "start_sec": round(s, 2), "end_sec": round(min(duration, s + win), 2),
                    **sc})
    return out


def track_video(tid, features):
    """The contract's TrackVideo (relative /media URLs; store.with_urls makes them absolute)."""
    return {"video_url": f"/media/{tid}/{features['proxy']}",
            "duration_sec": features["duration_sec"],
            "filmstrip_url": f"/media/{tid}/{features['filmstrip']}",
            "filmstrip_frames": features["filmstrip_frames"],
            "activity": features["activity"],
            "segments": pick_segments(features, features["duration_sec"])}
