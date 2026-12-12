"""User video: analysis, proposed segments and segment scores (v2, part 2 of the plan).

One ffmpeg pass decodes the upload once and writes three outputs:
- 160x224 grayscale frames at 4 fps, piped as raw bytes into numpy (the features),
- a small H.264 proxy (+faststart, no audio) used for playback and for rendering clips,
- a filmstrip sprite (FILMSTRIP_FRAMES frames side by side, 90 px high).

Landscape (and square) uploads become vertical 9:16 clips by a CENTER CROP (render() crops the proxy).
So for them the proxy keeps enough height for a sharp crop (see analyze_video), and the features are
computed on the center 9:16 crop of each frame: segment scores describe what the clip will show, not the
sides that get cut away. The filmstrip stays the full frame (the UI draws the crop guide). Portrait
sources are handled as before.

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
import os
import subprocess
import time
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
LAND_MIN_H = 1080            # landscape proxy height floor (when the source has it): crop >= ~608 px wide
PROBE_TIMEOUT = 20
FFMPEG_TIMEOUT = 150
FF_THREADS = str(max(1, int(os.getenv("VIDEO_FF_THREADS", "2"))))   # see analyze_video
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
    """Duration (s) of a readable video, or BadVideo.

    The duration is the VIDEO stream's, not the container's (format.duration is the longest stream: a
    file with 8 s of picture and 30 s of audio would otherwise get segments with no picture). Falls back
    to format.duration only when the video stream carries none (some mkv/webm). analyze_video clamps it
    again to the frames actually decoded."""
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
        dur = float(video[0].get("duration") or (info.get("format") or {}).get("duration") or 0)
    except ValueError:
        dur = 0.0
    if not dur or not math.isfinite(dur):
        raise BadVideo("Nu pot afla durata video-ului.")
    _check_length(dur)
    return dur


def _check_length(dur):
    if dur < MIN_SEC:
        raise BadVideo("Video-ul e prea scurt: are nevoie de cel puțin 5 secunde.")
    if dur > MAX_SEC:
        raise BadVideo("Video-ul e prea lung: maximum 180 de secunde (3 minute).")


def _laplacian_var(f):
    lap = (f[:-2, 1:-1] + f[2:, 1:-1] + f[1:-1, :-2] + f[1:-1, 2:] - 4 * f[1:-1, 1:-1])
    return float(lap.var())


def analyze_video(path, out_dir, proxy_short=720, crf=28):
    """Analyse `path`, write the proxy, filmstrip and video.json into out_dir. Returns the features.

    proxy_short: portrait sources: the proxy's short side (width) in px, as before (720 live; the frozen
    demo uses a smaller one). Landscape/square sources (iw >= ih) are center-cropped to 9:16 when rendered,
    so their proxy is sized by HEIGHT: height = min(source height, max(LAND_MIN_H, proxy_short * 16/9)),
    width proportional. proxy_short is then the wanted crop width (720 -> 1280 px high), never less than
    ~608 px (LAND_MIN_H = 1080) when the source allows. The proxy keeps ONLY that center 9:16 crop: a
    1920x1080 source gets a 608x1080 proxy (upscaled 1.19x to 720x1280 in the clips), not the full
    1920x1080 frame, which nothing downstream shows and which cost 3x the memory and encode time.
    Files get a random token in their name so a re-upload never hits a stale browser cache.
    Outputs are written under temporary names and only renamed on success.
    """
    out_dir = Path(out_dir)
    dur = probe(path)
    token = uuid.uuid4().hex[:6]
    proxy, strip = f"video-{token}.mp4", f"filmstrip-{token}.jpg"
    tmp_proxy, tmp_strip = out_dir / f".tmp-{proxy}", out_dir / f".tmp-{strip}"
    short = int(proxy_short) // 2 * 2
    land_h = max(LAND_MIN_H, int(round(short * 16 / 9))) // 2 * 2
    # expressions (not ffprobe's width/height) so rotated phone footage is judged after autorotation
    # Three simple passes instead of one graph with split=3 and three outputs. On Railway's ffmpeg (7.1) the
    # single pass held full-size decoded frames in its queues: a 12 s 1080p upload took the container from
    # 510 MB to its 953 MB limit in two seconds and the whole API was killed. In a linear chain every frame
    # is scaled down right after decoding, so nothing large is ever queued.
    # -threads: ffmpeg sizes its thread pools (and their frame buffers) from the host's core count, and the
    # container sees every core of a large host; a few threads keep the memory small and predictable.
    base = ["ffmpeg", "-y", "-nostdin", "-loglevel", "error", "-threads", FF_THREADS]
    deadline = time.monotonic() + FFMPEG_TIMEOUT

    def run(*args):
        left = deadline - time.monotonic()
        if left <= 0:
            raise subprocess.TimeoutExpired(args[0], FFMPEG_TIMEOUT)
        return subprocess.run([*base, *args], capture_output=True, timeout=left)

    try:
        try:
            # 1) proxy = only what a clip can show: landscape is scaled by height, then cut to its center
            #    9:16. Expressions (not ffprobe's width/height), so rotated phone footage is judged after
            #    autorotation.
            p1 = run("-i", str(path), "-vf",
                     f"fps=30,scale='if(gte(iw,ih),-2,{short})':'if(gte(iw,ih),trunc(min(ih,{land_h})/2)*2,-2)',"
                     f"crop='if(gte(iw,ih),trunc(ih*9/32)*2,iw)':ih,setsar=1,format=yuv420p",
                     "-an", "-c:v", "libx264", "-threads", FF_THREADS, "-preset", "veryfast", "-crf", str(crf),
                     "-g", "30", "-movflags", "+faststart", "-f", "mp4", str(tmp_proxy))
            # 2) filmstrip of the full frame (the timeline shows what was uploaded)
            p2 = run("-i", str(path), "-vf",
                     f"fps={FILMSTRIP_FRAMES}/{dur:.3f},scale=-2:{FILMSTRIP_H},tile={FILMSTRIP_FRAMES}x1",
                     "-frames:v", "1", "-q:v", "4", "-f", "image2", str(tmp_strip))
            # 3) analysis frames from the proxy, i.e. from exactly what the clips will show
            r = run("-i", str(tmp_proxy), "-vf", f"fps={RATE},scale={FW}:{FH},format=gray",
                    "-f", "rawvideo", "-pix_fmt", "gray", "pipe:1")
        except subprocess.TimeoutExpired:
            raise BadVideo("Analiza video-ului a durat prea mult. Încearcă un clip mai scurt.")
        if p1.returncode != 0 or p2.returncode != 0:
            raise BadVideo("Nu pot decoda video-ul. Încearcă un fișier mp4 sau mov.")
        n = len(r.stdout) // (FW * FH)
        if r.returncode != 0 or n < 2 or not tmp_proxy.exists() or not tmp_strip.exists():
            raise BadVideo("Nu pot decoda video-ul. Încearcă un fișier mp4 sau mov.")
        # never past the decoded picture (a stream duration can be off; the frames are the truth)
        dur = min(dur, n / RATE)
        _check_length(dur)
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


def _starts(duration, win):
    last = max(0.0, duration - win)
    return sorted(set([round(float(s), 2) for s in np.arange(0, last + 1e-6, 0.5)] + [round(last, 2)]))


def _best_disjoint_triple(scored, gap):
    """Indices (a, b, c) into `scored` (sorted by start) with starts >= gap apart and the highest total
    score, or None. O(n log n): suffix maxima of the best later window and of the best later pair."""
    st = [s for s, _ in scored]
    sc = [x["score"] for _, x in scored]
    n = len(st)
    nxt = [int(np.searchsorted(st, st[i] + gap - 1e-6)) for i in range(n)]
    best1 = [None] * (n + 1)                     # best1[j]: (score, idx) of the best window at index >= j
    for j in range(n - 1, -1, -1):
        cand = (sc[j], -j)
        best1[j] = cand if best1[j + 1] is None or cand > best1[j + 1] else best1[j + 1]
    best2 = [None] * (n + 1)                     # best2[j]: best pair (b, c) with b at index >= j
    for j in range(n - 1, -1, -1):
        c = best1[nxt[j]] if nxt[j] < n else None
        cand = (sc[j] + c[0], -j, c[1]) if c else None
        best2[j] = max((x for x in (cand, best2[j + 1]) if x is not None), default=None)
    best = None
    for i in range(n):
        p = best2[nxt[i]] if nxt[i] < n else None
        if p:
            cand = (sc[i] + p[0], -i, p[1], p[2])
            best = max(best, cand) if best else cand
    return None if best is None else (-best[1], -best[2], -best[3])


def pick_segments(features, duration):
    """Exactly 3 segments, 5-15 s each, inside the video, ordered v1, v2, v3 with v1 the best.

    1. Greedy top 3 without overlap with the proposed window (as hooks._pick).
    2. If greedy gets stuck (short videos: an early pick blocks the rest), the best non-overlapping triple
       (exact search), trying windows from the proposed length down to 5 s; the triple with the highest
       total wins. An 18 s video gets 3 disjoint windows of 5-6 s this way.
    3. Only when 3 disjoint windows of >= 5 s cannot fit (video under 15 s): overlap is allowed, but the
       spacing rule is relaxed in steps (win/2, win/4, 0) rather than dropped."""
    win = min(_window(duration), duration)
    scored = [(s, score_segment(features, s, s + win)) for s in _starts(duration, win)]
    order = sorted(range(len(scored)), key=lambda i: (-scored[i][1]["score"], scored[i][0]))

    def greedy(gap):
        picked = []
        for i in order:
            if all(abs(scored[i][0] - scored[j][0]) >= gap - 1e-6 for j in picked):
                picked.append(i)
            if len(picked) == 3:
                break
        return picked

    picked = greedy(win)
    chosen = [(scored[i][0], win, scored[i][1]) for i in picked]
    if len(picked) < 3:
        best = None
        widths = [win] + [w for w in np.arange(math.floor(win * 2) / 2, SEG_MIN - 1e-6, -0.5) if w < win - 1e-6]
        for w in (float(w) for w in widths if 3 * w <= duration + 1e-6):
            sc_w = scored if w == win else [(s, score_segment(features, s, s + w)) for s in _starts(duration, w)]
            t = _best_disjoint_triple(sc_w, w)
            if t:
                total = sum(sc_w[i][1]["score"] for i in t)
                if best is None or total > best[0]:
                    best = (total, [(sc_w[i][0], w, sc_w[i][1]) for i in t])
        if best:
            chosen = best[1]
        else:
            for gap in (win / 2, win / 4, 0.0):
                picked = greedy(gap)
                if len(picked) == 3:
                    break
            while len(picked) < 3:                      # very short video: repeat the best window
                picked.append(order[0])
            chosen = [(scored[i][0], win, scored[i][1]) for i in picked]
    chosen.sort(key=lambda c: (-c[2]["score"], c[0]))
    return [{"segment_id": f"v{k}", "start_sec": round(s, 2), "end_sec": round(min(duration, s + w), 2), **sc}
            for k, (s, w, sc) in enumerate(chosen, 1)]


def track_video(tid, features):
    """The contract's TrackVideo (relative /media URLs; store.with_urls makes them absolute)."""
    return {"video_url": f"/media/{tid}/{features['proxy']}",
            "duration_sec": features["duration_sec"],
            "filmstrip_url": f"/media/{tid}/{features['filmstrip']}",
            "filmstrip_frames": features["filmstrip_frames"],
            "activity": features["activity"],
            "segments": pick_segments(features, features["duration_sec"])}
