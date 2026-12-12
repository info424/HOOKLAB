"""Render vertical video variants with ffmpeg. Follows the handoff (step 3, hour 3-6).

Per hook, 3 styles: lyric (15 s, cut every 8 beats, text at the bottom), punch (9 s, a cut on each
of the first beats, text at the top), pov (12 s, cut every 4 beats). Team-filmed b-roll, cut on the
song's beats, audio starting right at the hook.

Deviations from the handoff (bug fixes / gaps):
- BROLL and FONT are anchored to the api/ folder (like store.ROOT), not the CWD. BROLL is read at
  call time so tests can monkeypatch it; empty BROLL raises a clear RuntimeError.
- cut_points falls back to an even beat grid (from the median beat period, or 120 BPM) when the
  window has too few detected beats, so every style still gets cuts.
- Cut points are snapped to whole frames and every segment is rendered with an exact frame count,
  so the concatenated video covers the full clip length (no short/empty/frozen segments).
- B-roll offsets use the clip's real duration (ffprobe); clips shorter than the segment are looped
  with -stream_loop -1 instead of coming out short.
- No `concat -c copy` intermediate: the concat demuxer feeds the final encode directly
  (one encode fewer, no timestamp glitches at the joins).
- Clip length is capped to the audio left after the hook start (hook near the end of the song),
  and that real length is returned; output uses -t instead of -shortest.
- Caption/list files are written as UTF-8 explicitly (Docker's default locale may be ASCII, which
  would crash on ă â î ș ț). Lines are centered with text_align=C when this ffmpeg supports it.
- Output is forced to yuv420p + SAR 1 so phone footage (10-bit HDR, odd SAR) plays everywhere.
- ffmpeg errors raise RuntimeError with ffmpeg's stderr, so the job can fail with a reason.
"""
import functools
import random
import subprocess
import tempfile
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # api/
BROLL = sorted((ROOT / "assets" / "broll").glob("*.mp4"))
FONT = str(ROOT / "assets" / "fonts" / "Inter-Bold.ttf")
FPS = 30
STYLES = {                      # clip length and how many beats between cuts
    "lyric": {"length": 15.0, "every": [8]},
    "punch": {"length": 9.0,  "every": [1, 1, 1, 1, 2]},   # first 4 cuts on every beat, then every 2
    "pov":   {"length": 12.0, "every": [4]},
}
MIN_SEG = 0.2  # seconds; shorter segments are merged into the previous one


def ff(*args):
    r = subprocess.run(["ffmpeg", "-y", "-nostdin", "-loglevel", "error", *args],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {r.stderr.strip()[-800:]}")


@functools.lru_cache(maxsize=None)
def probe_duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=nw=1:nk=1", str(path)], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


@functools.lru_cache(maxsize=1)
def _has_text_align():
    r = subprocess.run(["ffmpeg", "-hide_banner", "-h", "filter=drawtext"], capture_output=True, text=True)
    return "text_align" in r.stdout


def _beat_grid(beats, start, length):
    """Beat times relative to the hook start; an even grid if the window has too few beats."""
    rel = [b - start for b in beats if start <= b < start + length]
    diffs = sorted(b - a for a, b in zip(beats, beats[1:]) if b > a)
    period = diffs[len(diffs) // 2] if diffs else 0.5          # median beat period, else 120 BPM
    period = min(max(period, 0.25), 2.0)
    if len(rel) < 0.5 * length / period:                        # few/no beats detected here
        first = rel[0] if rel else 0.0
        rel = [first + k * period for k in range(int((length - first) / period) + 1)]
    return rel


def cut_points(beats, start, length, every):
    pts, i, k = [0.0], 0, 0
    rel = _beat_grid(beats, start, length)
    while True:
        i += every[min(k, len(every) - 1)]; k += 1
        if i >= len(rel): break
        pts.append(rel[i])
    # snap to frames, keep segments >= MIN_SEG, always end exactly at `length`
    out = [0.0]
    for p in pts[1:]:
        p = round(p * FPS) / FPS
        if p - out[-1] >= MIN_SEG and length - p >= MIN_SEG:
            out.append(p)
    return out + [length]


def _esc(path):
    """Quote a path for use inside an ffmpeg filter argument."""
    return "'" + str(path).replace("\\", "/").replace("'", r"'\''") + "'"


def _footage_starts(rnd, fs, fe, pts):
    """Footage rule (v2): with the user's video, the clip is as long as the chosen video segment
    [fs, fe] and the style's beat-grid cut points jump between sub-windows of that segment instead of
    between b-roll clips. The segment is split into as many equal sub-windows as the clip has cut parts;
    part 0 plays the segment's opening (that is what the segment's opening score measured), the other
    parts take the remaining sub-windows in a seeded shuffled order, each starting at its sub-window's
    start (moved back if needed so the part never runs past fe)."""
    k = len(pts) - 1
    sub = (fe - fs) / k
    order = list(range(1, k))
    rnd.shuffle(order)
    out = []
    for n, w in enumerate([0] + order):
        seg = pts[n + 1] - pts[n]
        out.append(max(fs, min(fs + w * sub, fe - seg)))
    return out


def render(track_dir, hook, beats, style, caption, seed=0, footage=None):
    """footage: optional (proxy_path, start_sec, end_sec) of the user's video segment, see _footage_starts.
    Without it the clip uses team b-roll exactly as before."""
    broll = list(BROLL)
    if not broll and not footage:
        raise RuntimeError("No b-roll clips: put the team's vertical .mp4 clips in api/assets/broll/")
    cfg = STYLES[style]
    want = cfg["length"] if not footage else float(footage[2]) - float(footage[1])
    wav = Path(track_dir) / "track.wav"
    available = probe_duration(wav) - hook["start_sec"]
    length = round(min(want, available) * FPS) / FPS if available > 0 else want
    if length < 1.0:
        raise RuntimeError(f"Hook {hook['hook_id']} starts too close to the end of the track")
    pts = cut_points(beats, hook["start_sec"], length, cfg["every"])
    rnd = random.Random(f"{hook['hook_id']}-{style}-{seed}")
    out = Path(track_dir) / f"{hook['hook_id']}-{style}.mp4"
    starts = _footage_starts(rnd, float(footage[1]), float(footage[1]) + length, pts) if footage else None
    with tempfile.TemporaryDirectory() as tmp:
        parts = []
        for n, (a, b) in enumerate(zip(pts, pts[1:])):
            clip = rnd.choice(broll) if not footage else footage[0]
            frames = round(b * FPS) - round(a * FPS)
            seg = frames / FPS
            dur = probe_duration(clip)
            if footage:                                      # user's video: its sub-window (proxy is CFR 30)
                pre = ["-ss", f"{starts[n]:.3f}"]
            elif dur >= seg + 0.2:
                pre = ["-ss", f"{rnd.uniform(0, min(3.0, dur - seg - 0.1)):.2f}"]
            else:                                            # clip shorter than the segment: loop it
                pre = ["-stream_loop", "-1"]
            p = f"{tmp}/c{n}.mp4"
            ff(*pre, "-i", str(clip), "-an",
               "-vf", f"scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,setsar=1,fps={FPS}"
                      # footage near the video's end: hold the last frame rather than come out short
                      + (",tpad=stop_mode=clone:stop_duration=2" if footage else ""),
               "-frames:v", str(frames), "-pix_fmt", "yuv420p",
               # throwaway intermediate, re-encoded below: cheapest preset, high quality so nothing is lost
               "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18", p)
            parts.append(p)
        Path(f"{tmp}/list.txt").write_text("".join(f"file '{p}'\n" for p in parts), encoding="utf-8")
        Path(f"{tmp}/cap.txt").write_text("\n".join(textwrap.wrap(caption, 20)),  # textfile = no escaping
                                          encoding="utf-8")
        y = "h*0.70" if style != "punch" else "h*0.12"
        align = ":text_align=C" if _has_text_align() else ""
        ff("-f", "concat", "-safe", "0", "-i", f"{tmp}/list.txt",
           "-ss", str(hook["start_sec"]), "-t", f"{length:.3f}", "-i", str(wav),
           "-map", "0:v", "-map", "1:a",
           "-vf", f"drawtext=fontfile={_esc(FONT)}:textfile={_esc(f'{tmp}/cap.txt')}:fontsize=54:"
                  f"fontcolor=white:borderw=5:bordercolor=black:line_spacing=10:expansion=none{align}:"
                  f"x=(w-text_w)/2:y={y},format=yuv420p",
           "-c:v", "libx264", "-preset", "superfast", "-crf", "23", "-r", str(FPS),
           "-c:a", "aac", "-b:a", "160k", "-t", f"{length:.3f}", "-movflags", "+faststart", str(out))
    ff("-ss", "0.5", "-i", str(out), "-frames:v", "1", "-vf", "scale=360:640", "-q:v", "3",
       str(out.with_suffix(".jpg")))
    return out, len(pts) - 1, length
