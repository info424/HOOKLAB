"""Hook detection with librosa. Algorithm from the handoff:
12 s windows, 1 s step, score = 45% energy + 25% onset density + 30% repetition (chorus comes back),
top 3 without overlap, start snapped to the nearest beat.

Deviations (contract fixes): always exactly 3 hooks, each fully inside the track and 8-15 s long.
"""
import numpy as np
import librosa

HOP = 512
SR = 22050
WAVE_POINTS = 400
MIN_DURATION = 20.0  # shorter audio can't give 3 useful hooks; the route rejects it

REASONS = {
    "Refren": "Energie mare și se repetă de mai multe ori în piesă.",
    "Drop": "Densitate mare de lovituri, intrare puternică.",
    "Vers puternic": "Energie peste media piesei, intrare clară.",
}


def _norm(a):
    a = np.asarray(a, dtype=float)
    return (a - a.min()) / (a.max() - a.min() + 1e-9)


def _pick(starts, S, win, n=3):
    """Greedy top-n without overlap; if the track is too short for that, allow overlap."""
    order = list(np.argsort(-S))
    picked = []
    for i in order:
        if all(abs(starts[i] - starts[j]) >= win for j in picked):
            picked.append(i)
        if len(picked) == n:
            return picked
    for i in order:  # fallback: fill with the best remaining windows
        if i not in picked:
            picked.append(i)
        if len(picked) == n:
            break
    return sorted(picked, key=lambda i: -S[i])


def analyze(wav_path, track_id, title, notes="", win=12.0, step=1.0, pins=None):
    """pins: optional list of hook start times (s), used only to build the demo cache by hand
    (scripts/pin_demo.py). Live uploads never pass it. Scores/labels still come from the analysis."""
    y, sr = librosa.load(str(wav_path), sr=SR, mono=True)
    dur = len(y) / sr
    win = min(win, max(8.0, dur - 1.0))
    fps = sr / HOP
    rms = librosa.feature.rms(y=y, hop_length=HOP)[0]
    onset = librosa.onset.onset_strength(y=y, sr=sr, hop_length=HOP)
    chroma = librosa.feature.chroma_stft(y=y, sr=sr, hop_length=HOP)
    tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr, hop_length=HOP)
    bpm = float(np.atleast_1d(tempo)[0])
    beats = librosa.frames_to_time(beat_frames, sr=sr, hop_length=HOP)

    starts = np.arange(0, max(dur - win, 1), step)
    sl = lambda f, t: f[..., int(t * fps):int((t + win) * fps)]
    E = _norm([sl(rms, t).mean() for t in starts])          # energy
    O = _norm([sl(onset, t).mean() for t in starts])        # onset density
    C = np.array([sl(chroma, t).mean(axis=1) for t in starts])
    C = C / (np.linalg.norm(C, axis=1, keepdims=True) + 1e-9)
    sim = C @ C.T
    far = np.abs(starts[:, None] - starts[None, :]) > 20     # only repeats far apart in time
    R = _norm(((sim > 0.92) & far).sum(axis=1))              # how often the section comes back = chorus
    S = 0.45 * E + 0.25 * O + 0.30 * R

    out = []
    if pins:
        picked = [int(np.argmin(np.abs(starts - float(p)))) for p in pins]
        picked = sorted(dict.fromkeys(picked), key=lambda i: -S[i])   # contract: sorted by score
    else:
        picked = _pick(starts, S, win)
    for rank, i in enumerate(picked, 1):
        t0 = float(starts[i])
        if len(beats):   # snap to the nearest beat, but never move the hook more than 1 s
            b = float(beats[np.argmin(np.abs(beats - t0))])
            t0 = b if abs(b - t0) <= 1.0 else t0
        t0 = max(0.0, min(t0, dur - win))                    # keep the whole hook inside the track
        label = "Refren" if R[i] > 0.6 else ("Drop" if O[i] > 0.7 else "Vers puternic")
        # v2: the numbers behind the pick, for the caption scorer's "fit" criterion (internal, see store).
        f0 = int(t0 * fps)
        before, opening = rms[max(0, f0 - int(2 * fps)):f0], rms[f0:f0 + int(2 * fps)]
        rise = float(opening.mean() / (before.mean() + 1e-9)) if len(before) and len(opening) else 1.0
        feats = {"bpm": round(bpm), "energy": round(float(E[i]), 2), "onsets": round(float(O[i]), 2),
                 "repetition": round(float(R[i]), 2), "energy_rise": round(min(rise, 9.99), 2)}
        out.append({"hook_id": f"h{rank}", "start_sec": round(t0, 2), "end_sec": round(t0 + win, 2),
                    # raw combined score (not scaled to the best window), so h1 isn't always 100
                    "score": int(np.clip(round(100 * S[i]), 0, 100)), "label": label,
                    "reason": REASONS[label], "audio_feats": feats})

    bins = np.array_split(np.abs(y), WAVE_POINTS)
    wave = _norm([b.max() if len(b) else 0 for b in bins])
    return {"track_id": track_id, "title": title, "notes": notes, "duration_sec": round(dur, 2),
            "bpm": round(bpm), "audio_url": f"/media/{track_id}/audio.mp3",
            "waveform": [round(float(v), 3) for v in wave], "hooks": out,
            "beats": [round(float(b), 3) for b in beats]}    # internal; stripped by store.with_urls
