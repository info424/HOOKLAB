"""v2 scoring model: the default model, and a model adapted to the user's own results (CSV).

- DEFAULT holds today's numbers exactly, so scoring.score(model=DEFAULT) == scoring.score(model=None).
- parse_csv(raw) reads our template (tolerant headers, `,` or `;`, decimal comma, `#` comments).
  Errors raise CsvError (a ValueError) with a Romanian message; CsvTooLarge for > 1 MB.
  File contents are never logged.
- fit(rows) shrinks every move toward the default with confidence c = n / (n + 10), caps it, and
  writes one Romanian sentence per change. With 3-30 videos anything beyond that would be noise.
- load_model / save_model / reset_model keep the model in data/model.json, behind an account_id so
  per-account models are a storage change later, not a redesign.

The model is global state on a public demo backend, so it is NEVER applied implicitly: only
POST /api/tracks/{id}/rescore uses it. Everything else scores with DEFAULT.
"""
import copy
import csv
import io
import json
import math
import os
import re
import unicodedata

import numpy as np

from . import rubric, store

MAX_BYTES = 1024 * 1024
MAX_ROWS = 500
MIN_ROWS = 3
SHRINK = 10           # c = n / (n + SHRINK)
MAX_LEN_SHIFT = 3.0   # seconds a length band edge may move
MAX_DENS_SHIFT = 0.3  # cuts per second a density band edge may move
MAX_W_SHIFT = 3       # points a caption criterion weight may move
SKIP_HIGH = 0.25      # mean 3-second skip rate above this counts as high
CORR_GAIN = 6.0       # weight points per unit of correlation (before c and the cap)

DEFAULT = {
    "length_band": [7.0, 15.0], "length_full": 25, "length_slope": 3,
    "density_band": [0.5, 1.5], "density_full": 25, "density_slope": 20,
    "caption_weights": dict(rubric.DEFAULT_WEIGHTS),
    "hook_factor": 0.30,          # hook part = factor * hook score when the hook starts in the first second
    "late_hook_factor": 0.15,     # ... and this factor when it starts later (hook_offset > 1 s)
}


def default_params():
    return copy.deepcopy(DEFAULT)


def default_info():
    return {"kind": "default", "n_videos": 0, "confidence": 0.0, "changes": [], "sample": False}


# ---------------------------------------------------------------------------- CSV parsing
class CsvError(ValueError):
    """Bad CSV; the message is Romanian and safe to show (never contains file contents)."""


class CsvTooLarge(CsvError):
    pass


REQUIRED = ("variant_id", "caption_text", "duration_sec", "views", "avg_watch_seconds", "completion_rate")
OPTIONAL = ("platform", "posted_at", "checked_at", "likes", "comments", "shares", "saves",
            "skip_3s_rate", "cuts_per_sec", "retention_points")
NUMERIC = ("duration_sec", "views", "avg_watch_seconds", "completion_rate", "likes", "comments",
           "shares", "saves", "skip_3s_rate", "cuts_per_sec")

# normalised header (lowercase, no diacritics, non-alphanumerics -> "_") -> canonical column
ALIASES = {
    "id": "variant_id", "video_id": "variant_id", "clip_id": "variant_id", "varianta": "variant_id",
    "id_varianta": "variant_id", "id_clip": "variant_id", "clip": "variant_id",
    "caption": "caption_text", "text": "caption_text", "textul": "caption_text", "descriere": "caption_text",
    "text_pe_video": "caption_text", "titlu": "caption_text",
    "duration": "duration_sec", "duration_s": "duration_sec", "length": "duration_sec", "length_sec": "duration_sec",
    "durata": "duration_sec", "durata_sec": "duration_sec", "durata_s": "duration_sec", "lungime": "duration_sec",
    "secunde": "duration_sec",
    "view": "views", "plays": "views", "vizualizari": "views", "afisari": "views", "redari": "views",
    "avg_watch_time": "avg_watch_seconds", "average_watch_time": "avg_watch_seconds",
    "avg_watch_sec": "avg_watch_seconds", "avg_watch": "avg_watch_seconds",
    "average_watch_seconds": "avg_watch_seconds", "timp_mediu": "avg_watch_seconds",
    "timp_mediu_vizionare": "avg_watch_seconds", "timp_mediu_de_vizionare": "avg_watch_seconds",
    "completion": "completion_rate", "completion_pct": "completion_rate", "completion_percent": "completion_rate",
    "watched_full_video": "completion_rate", "finalizare": "completion_rate", "rata_finalizare": "completion_rate",
    "rata_de_finalizare": "completion_rate", "vizionat_complet": "completion_rate",
    "platforma": "platform", "data_postarii": "posted_at", "postat_la": "posted_at", "posted": "posted_at",
    "data_verificarii": "checked_at", "verificat_la": "checked_at", "checked": "checked_at",
    "aprecieri": "likes", "comentarii": "comments", "distribuiri": "shares", "salvari": "saves",
    "skip_3s": "skip_3s_rate", "skip_rate": "skip_3s_rate", "skip_3s_pct": "skip_3s_rate",
    "rata_skip_3s": "skip_3s_rate", "sarit_in_3s": "skip_3s_rate",
    "cuts_per_second": "cuts_per_sec", "taieturi_pe_secunda": "cuts_per_sec", "taieturi_pe_sec": "cuts_per_sec",
    "retention": "retention_points", "retention_curve": "retention_points", "retentie": "retention_points",
    "puncte_retentie": "retention_points",
}


def _norm_header(h):
    h = unicodedata.normalize("NFKD", (h or "").strip().lstrip("﻿")).encode("ascii", "ignore").decode()
    h = re.sub(r"[^a-z0-9]+", "_", h.lower()).strip("_")
    return h if h in REQUIRED or h in OPTIONAL else ALIASES.get(h, h)


def _num(s):
    """'1 234', '0,45', '45%', '12.5' -> float; '' -> None; garbage -> ValueError."""
    s = (s or "").strip().replace(" ", "").replace(" ", "").rstrip("%")
    if not s:
        return None
    if "," in s and "." not in s:
        s = s.replace(",", ".")
    elif "," in s and "." in s:  # 1.234,5 or 1,234.5: the last one is the decimal mark
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    v = float(s)
    if not math.isfinite(v):
        raise ValueError
    return v


def _retention(s):
    """'0:100;3:72;6:51' -> [(0.0, 1.0), (3.0, 0.72), (6.0, 0.51)] sorted by time; '' -> None."""
    s = (s or "").strip()
    if not s:
        return None
    pts = []
    for part in re.split(r"[;|/ ]+", s):
        if not part:
            continue
        t, _, r = part.partition(":")
        pts.append((_num(t), _num(r)))
    if not pts or any(t is None or r is None for t, r in pts):
        raise ValueError
    if max(r for _, r in pts) > 1.0:
        pts = [(t, r / 100.0) for t, r in pts]
    return sorted((t, min(1.0, max(0.0, r))) for t, r in pts)


def _decode(raw):
    for enc in ("utf-8-sig", "cp1250", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    raise CsvError("Nu pot citi fișierul: salvează-l ca CSV UTF-8.")


def parse_csv(raw: bytes):
    """Bytes of our CSV template -> list of row dicts (canonical keys, numbers as float or None)."""
    if len(raw) > MAX_BYTES:
        raise CsvTooLarge("Fișierul CSV are peste 1 MB.")
    text = _decode(raw)
    lines = [ln for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
    if not lines:
        raise CsvError("Fișierul CSV e gol.")
    head = lines[0]
    delim = ";" if head.count(";") > head.count(",") else ("\t" if head.count("\t") > head.count(",") else ",")
    try:
        table = list(csv.reader(io.StringIO("\n".join(lines)), delimiter=delim))
    except csv.Error:
        raise CsvError("Fișierul nu are formatul CSV așteptat.") from None
    cols = [_norm_header(h) for h in table[0]]
    missing = [c for c in REQUIRED if c not in cols]
    if missing:
        raise CsvError(f"Lipsesc coloanele obligatorii: {', '.join(missing)}. Folosește fișierul șablon.")
    body = [r for r in table[1:] if any((c or "").strip() for c in r)]
    if not body:
        raise CsvError("Fișierul nu are niciun rând cu date.")
    if len(body) > MAX_ROWS:
        raise CsvError(f"Fișierul are {len(body)} de rânduri; maximul e {MAX_ROWS}.")
    idx = {c: cols.index(c) for c in REQUIRED + OPTIONAL if c in cols}
    rows = []
    for line_no, r in enumerate(body, start=2):
        row = {}
        for c, i in idx.items():
            cell = r[i] if i < len(r) else ""
            try:
                if c in NUMERIC:
                    row[c] = _num(cell)
                elif c == "retention_points":
                    row[c] = _retention(cell)
                else:
                    row[c] = (cell or "").strip()[:300]
            except ValueError:
                raise CsvError(f"Rândul {line_no}: coloana {c} trebuie să fie un număr.") from None
        rows.append(row)
    # rates may be 0-1 or 0-100: decide per column, for the whole file
    for c in ("completion_rate", "skip_3s_rate"):
        vals = [r.get(c) for r in rows if r.get(c) is not None]
        pct = bool(vals) and max(vals) > 1.0
        for r in rows:
            if r.get(c) is not None:
                r[c] = min(1.0, max(0.0, r[c] / 100.0 if pct else r[c]))
    return rows


# ---------------------------------------------------------------------------- fitting
_CONCRETE = re.compile(r"\d|\b(ora|ore|noaptea|dimineața|dimineata|seara|azi|ieri|mâine|maine|luni|marți|"
                       r"miercuri|joi|vineri|sâmbătă|sambata|duminică|duminica|metrou|autobuz|tramvai|"
                       r"bucătărie|bucatarie|mașină|masina|sală|sala|bloc|balcon|liceu|facultate|"
                       r"concert|nuntă|nunta|vară|vara|iarnă|iarna)\b", re.I)
_EMOTION = re.compile(r"\b(iubesc|iubire|dor|plâng|plang|lacrimi|frică|frica|fericit|fericită|nebun|nebunie|"
                      r"inimă|inima|suflet|furie|rupe|explodează|exploda|pielea de găină|fiori|urlu|"
                      r"singur|singură|emoție|emotie|energie)\b", re.I)
_ADDRESS = re.compile(r"\b(tu|te|ți|ti|tău|tau|ta|tale|voi|vă|va|ai|asculți|asculti|știi|stii)\b", re.I)


def _caption_fracs(text):
    """Caption text -> rubric fractions {key: 0..1}.

    Uses agent A's captions.score_caption_rules when it exists; otherwise this small local fallback.
    TODO(C, after A merges): drop the fallback and call captions.score_caption_rules directly.
    """
    try:
        from .captions import score_caption_rules  # agent A, v2
        f = score_caption_rules(text)
        if isinstance(f, dict) and all(k in f for k in rubric.KEYS):
            return {k: min(1.0, max(0.0, float(f[k] or 0))) for k in rubric.KEYS}
    except Exception:
        pass
    text = text or ""
    words = len(text.split())
    return {
        "curiosity": 1.0 if re.search(r"\d", text) else (0.6 if _CONCRETE.search(text) else 0.2),
        "emotion": 1.0 if _EMOTION.search(text) else 0.3,
        "address": 1.0 if (_ADDRESS.search(text) or "?" in text) else 0.0,
        "brevity": 0.0 if words == 0 else (1.0 if 3 <= words <= 8 else (0.6 if words <= 12 else 0.25)),
        "fit": 0.5,  # needs the hook moment; unknown from a CSV row
    }


def _outcome(r):
    d = r.get("duration_sec")
    if not d or d <= 0:
        return None
    if r.get("completion_rate") is not None:
        return r["completion_rate"]
    w = r.get("avg_watch_seconds")
    return None if w is None or w < 0 else min(1.0, w / d)


def _t50(points):
    """Seconds at which retention first falls under 50% (linear interpolation); None if it never does."""
    for (t0, r0), (t1, r1) in zip(points, points[1:]):
        if r0 >= 0.5 > r1:
            return t0 + (t1 - t0) * (r0 - 0.5) / (r0 - r1) if r0 != r1 else t1
    return None


def _move(old, target, c, cap):
    return old + max(-cap, min(cap, c * (target - old)))


def _fmt_s(x):
    return f"{x:g}"


def _fmt_d(x):
    return f"{x:.1f}".replace(".", ",")


def _pct(x):
    return f"{round(100 * x)}%"


def _better_half(rows, z):
    order = np.argsort(-z, kind="stable")
    return [rows[i] for i in order[: max(2, (len(rows) + 1) // 2)]]


def _fit_length(params, rows, z, c, changes):
    lo, hi = params["length_band"]
    best = np.array([r["duration_sec"] for r in _better_half(rows, z)])
    t_lo, t_hi = float(np.percentile(best, 25)), float(np.percentile(best, 75))
    s_lo, s_hi = t_lo, t_hi  # the story told in the sentence: durations of the better half
    # a clip whose retention never falls under 50% held at least half the viewers for its whole length
    t50s = [_t50(r["retention_points"]) or r["duration_sec"] for r in rows if r.get("retention_points")]
    note = ""
    if len(t50s) >= MIN_ROWS:
        m = float(np.median(t50s))
        t_hi = 0.5 * t_hi + 0.5 * m
        note = f" (jumătate din public pleacă în jur de secunda {_fmt_s(round(m))})"
    n_lo = round(_move(lo, t_lo, c, MAX_LEN_SHIFT))
    n_hi = round(_move(hi, max(t_hi, t_lo + 2), c, MAX_LEN_SHIFT))
    n_lo = max(3, n_lo)
    n_hi = max(n_lo + 2, min(60, n_hi))
    if [n_lo, n_hi] == [lo, hi]:
        return
    params["length_band"] = [float(n_lo), float(n_hi)]
    changes.append(f"Clipurile de {_fmt_s(round(s_lo))}–{_fmt_s(round(s_hi))} s au ținut publicul mai mult"
                   f"{note}: banda ideală s-a mutat de la {_fmt_s(lo)}–{_fmt_s(hi)} s "
                   f"la {_fmt_s(n_lo)}–{_fmt_s(n_hi)} s.")


def _fit_density(params, rows, z, c, changes):
    idx = [i for i, r in enumerate(rows) if r.get("cuts_per_sec") is not None and r["cuts_per_sec"] >= 0]
    if len(idx) < MIN_ROWS:
        return
    sub, zs = [rows[i] for i in idx], z[idx]
    lo, hi = params["density_band"]
    best = np.array([r["cuts_per_sec"] for r in _better_half(sub, zs)])
    t_lo, t_hi = float(np.percentile(best, 25)), float(np.percentile(best, 75))
    n_lo = round(max(0.1, _move(lo, t_lo, c, MAX_DENS_SHIFT)), 1)
    n_hi = round(_move(hi, max(t_hi, t_lo + 0.3), c, MAX_DENS_SHIFT), 1)
    n_hi = max(round(n_lo + 0.3, 1), n_hi)
    if [n_lo, n_hi] == [lo, hi]:
        return
    params["density_band"] = [n_lo, n_hi]
    changes.append(f"Clipurile cu {_fmt_d(t_lo)}–{_fmt_d(t_hi)} tăieturi pe secundă au mers mai bine: "
                   f"ritmul ideal s-a mutat de la {_fmt_d(lo)}–{_fmt_d(hi)} la {_fmt_d(n_lo)}–{_fmt_d(n_hi)} "
                   f"tăieturi pe secundă.")


def _fit_caption(params, rows, z, c, changes):
    fr = [_caption_fracs(r.get("caption_text", "")) for r in rows]
    base = {k: int(v) for k, v in params["caption_weights"].items()}
    raw = {}
    for k in rubric.KEYS:
        x = np.array([f[k] for f in fr], dtype=float)
        raw[k] = 0.0 if x.std() < 1e-9 or z.std() < 1e-9 else float(np.corrcoef(x, z)[0, 1]) * CORR_GAIN * c
    lo = {k: max(-MAX_W_SHIFT, 1 - base[k]) for k in rubric.KEYS}
    hi = {k: MAX_W_SHIFT for k in rubric.KEYS}
    d = dict(raw)
    for _ in range(50):  # zero-sum deltas inside the caps
        m = sum(d.values()) / len(d)
        d = {k: min(hi[k], max(lo[k], d[k] - m)) for k in rubric.KEYS}
    di = {k: int(round(v)) for k, v in d.items()}
    while sum(di.values()) != 0:  # fix rounding so the weights still sum to 20
        s = 1 if sum(di.values()) < 0 else -1
        room = [k for k in rubric.KEYS if lo[k] <= di[k] + s <= hi[k]]
        k = max(room, key=lambda k: s * (d[k] - di[k]))
        di[k] += s
    new = rubric.normalize_weights({k: base[k] + di[k] for k in rubric.KEYS})
    if new == base:
        return
    params["caption_weights"] = new
    labels = {k: lab for k, lab, _ in rubric.CRITERIA}
    up = sorted((k for k in rubric.KEYS if new[k] > base[k]), key=lambda k: -(new[k] - base[k]))
    down = sorted((k for k in rubric.KEYS if new[k] < base[k]), key=lambda k: new[k] - base[k])
    moves = ", ".join(f"„{labels[k]}” {base[k]}→{new[k]}" for k in up + down)
    # Credit a criterion only if it really correlated positively with retention: zero-sum rebalancing can
    # raise a weight whose own correlation was negative, and the sentence must not claim more than the data.
    credited = [k for k in up if raw[k] > 0]
    lead = (f"Textele care bifează „{labels[credited[0]]}” au ținut publicul mai mult" if credited
            else "Textele au contat altfel decât presupune modelul implicit")
    changes.append(f"{lead}: greutățile din nota pentru text s-au mutat ({moves}; totalul rămâne 20).")


def _fit_skip(params, rows, c, changes):
    sk = [r["skip_3s_rate"] for r in rows if r.get("skip_3s_rate") is not None]
    if len(sk) < MIN_ROWS:
        return
    m = float(np.mean(sk))
    if m <= SKIP_HIGH:
        return
    old = params["late_hook_factor"]
    new = round(old - c * 0.05 * min(1.0, (m - SKIP_HIGH) / 0.25), 2)
    if new >= old:
        return
    params["late_hook_factor"] = new
    changes.append(f"În medie {_pct(m)} dintre privitori au sărit peste clip în primele 3 s: un hook care nu "
                   f"pornește din prima secundă primește acum cel mult {round(100 * new)} din cele 30 de puncte "
                   f"pentru hook, nu {round(100 * old)}.")


def fit(rows, sample=False):
    """CSV rows -> (params, info). info has the ModelInfo shape."""
    params = default_params()
    usable = [dict(r, _y=y) for r in (rows or []) if (y := _outcome(r)) is not None]
    n = len(usable)
    if n < MIN_ROWS:
        why = (f"Am găsit {n} {'rând utilizabil' if n == 1 else 'rânduri utilizabile'} (cu durată și "
               f"rată de finalizare); e nevoie de cel puțin {MIN_ROWS}, așa că rămâne modelul implicit.")
        return params, dict(default_info(), changes=[why], sample=bool(sample))
    c = n / (n + SHRINK)
    y = np.array([r["_y"] for r in usable], dtype=float)
    z = (y - y.mean()) / y.std() if y.std() > 1e-9 else np.zeros_like(y)
    changes = []
    if z.any():
        _fit_length(params, usable, z, c, changes)
        _fit_density(params, usable, z, c, changes)
        _fit_caption(params, usable, z, c, changes)
    _fit_skip(params, usable, c, changes)
    if not changes:
        changes = ["Datele nu arată diferențe clare între clipuri, așa că benzile și greutățile rămân "
                   "cele implicite."]
    info = {"kind": "adapted", "n_videos": n, "confidence": round(c, 2), "changes": changes,
            "sample": bool(sample)}
    return params, info


# ---------------------------------------------------------------------------- storage
_ACCOUNT = re.compile(r"^[a-z0-9_-]{1,40}$")


def _path(account_id):
    if account_id == "default":
        return store.DATA / "model.json"
    if not _ACCOUNT.match(account_id or ""):
        raise ValueError("bad account_id")
    return store.DATA / f"model-{account_id}.json"


def _valid(params):
    try:
        ok = all(k in params for k in DEFAULT)
        ok = ok and len(params["length_band"]) == 2 and len(params["density_band"]) == 2
        return ok and set(params["caption_weights"]) == set(rubric.KEYS)
    except Exception:
        return False


def load_model(account_id="default"):
    """-> (params, info). Missing or unreadable file -> the default model."""
    p = _path(account_id)
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        if _valid(d["params"]) and d["info"]["kind"] in ("default", "adapted"):
            return d["params"], d["info"]
    except Exception:
        pass
    return default_params(), default_info()


def save_model(params, info, account_id="default"):
    p = _path(account_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps({"params": params, "info": info}, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, p)


def reset_model(account_id="default"):
    _path(account_id).unlink(missing_ok=True)
    return default_params(), default_info()
