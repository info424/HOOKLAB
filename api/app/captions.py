# app/captions.py — one LLM call (Gemini or Claude) for all 9 texts, with a guaranteed template fallback.
import json
import logging
import os
import re
import unicodedata

import anthropic
import httpx

log = logging.getLogger("hooklab.captions")

MODEL = "claude-opus-5-5"
STYLES = ("lyric", "punch", "pov")

try:   # constructing the client needs no key and no network; reads ANTHROPIC_API_KEY at call time
    client = anthropic.Anthropic(timeout=30.0, max_retries=1)
except Exception:   # never let caption setup break app startup
    client = None

ITEM = {"type": "object", "additionalProperties": False,
        "required": ["hook_id", "style", "caption", "post_text", "hashtags"],
        "properties": {"hook_id": {"type": "string"}, "style": {"type": "string", "enum": list(STYLES)},
                       "caption": {"type": "string"}, "post_text": {"type": "string"},
                       "hashtags": {"type": "array", "items": {"type": "string"}}}}
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["items"],
          "properties": {"items": {"type": "array", "items": ITEM}}}

STYLE_HINT = {"lyric": "versul sau ideea refrenului, ca un subtitlu",
              "punch": "o replică scurtă și amuzantă, ca un meme",
              "pov": "începe cu 'POV:' și descrie o situație în care asculți piesa"}

# Fallback captions: 3–8 words each, a different line per hook position (cycles after 3 hooks).
TEMPLATES = {
    "lyric": ["refrenul ăsta nu-ți mai iese din cap",
              "ascultă cum se aprinde totul aici",
              "partea pe care o fredonezi toată ziua"],
    "punch": ["când intră partea asta și uiți tot",
              "eu după prima ascultare: încă o dată",
              "vecinii când dau volumul la maxim"],
    "pov": ["POV: o ai în cap toată ziua",
            "POV: o asculți a zecea oară azi",
            "POV: refrenul intră exact când pleci"],
}
POST_TEMPLATES = ["{title}: partea asta trebuie ascultată tare. Pune-o pe repeat.",
                  "{title}, ascult-o până la capăt și spune-mi ce simți.",
                  "{title}. Salvează clipul și revino la el diseară."]
BASE_TAGS = ["muzicaromaneasca", "fyp", "newmusic"]
LABEL_TAGS = {"Refren": "refren", "Drop": "drop", "Vers puternic": "vers"}

MAX_CAPTION_WORDS = 8


def _unique(seq):
    seen, out = set(), []
    for x in seq:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


def template(track, hook_ids):
    title = str((track or {}).get("title") or "Piesa nouă").strip() or "Piesa nouă"
    labels = {h.get("hook_id"): h.get("label") for h in (track or {}).get("hooks") or [] if isinstance(h, dict)}
    out = []
    for i, h in enumerate(_unique(hook_ids or [])):
        tag = LABEL_TAGS.get(labels.get(h))
        tags = BASE_TAGS + ([tag] if tag else [])
        for s in STYLES:
            out.append({"hook_id": h, "style": s, "caption": TEMPLATES[s][i % 3],
                        "post_text": POST_TEMPLATES[i % 3].format(title=title), "hashtags": list(tags)})
    return out


def _clean_text(text):
    """Single line, no emoji / symbols / '#', collapsed spaces. Letters with diacritics are kept."""
    text = unicodedata.normalize("NFC", str(text))
    chars = []
    for ch in text:
        cat = unicodedata.category(ch)
        if ch in "\r\n\t  ":
            chars.append(" ")
        elif ch == "#" or cat in ("So", "Sk", "Cs", "Co", "Cn", "Cc", "Cf") or "︀" <= ch <= "️":
            continue
        else:
            chars.append(ch)
    return re.sub(r"\s+", " ", "".join(chars)).strip()


def _clean_caption(text):
    text = _clean_text(text).strip("\"'„”“«» ")
    words = text.split()
    if len(words) > MAX_CAPTION_WORDS:
        text = " ".join(words[:MAX_CAPTION_WORDS]).rstrip(",;:-–— ")
    return text


def _clean_hashtags(tags):
    out = []
    for t in tags if isinstance(tags, list) else []:
        t = re.sub(r"[^\w]", "", _clean_text(t), flags=re.UNICODE)   # drops '#', spaces, punctuation
        if t and t.lower() not in {x.lower() for x in out}:
            out.append(t)
    return out[:5]


def _sanitize(items, hook_ids):
    """Model items -> exactly one clean item per (hook_id, style), or None if anything is missing."""
    if not isinstance(items, list):
        return None
    got = {}
    for it in items:
        if not isinstance(it, dict):
            continue
        key = (it.get("hook_id"), it.get("style"))
        if key[0] not in hook_ids or key[1] not in STYLES or key in got:
            continue
        caption = _clean_caption(it.get("caption", ""))
        if key[1] == "pov":   # models sometimes drop the colon: "POV asculți..." -> "POV: asculți..."
            caption = re.sub(r"^POV\b[\s:\-–—]*", "POV: ", caption, flags=re.IGNORECASE)
        post_text = _clean_text(it.get("post_text", ""))[:300].strip()
        hashtags = _clean_hashtags(it.get("hashtags"))
        if not caption or not post_text or not hashtags:
            continue
        got[key] = {"hook_id": key[0], "style": key[1], "caption": caption,
                    "post_text": post_text, "hashtags": hashtags}
    need = [(h, s) for h in hook_ids for s in STYLES]
    if any(k not in got for k in need):
        return None
    return [got[k] for k in need]


def _final_text(resp):
    """Text of the final answer: blocks after the last server-side `fallback` switch point."""
    blocks = list(resp.content or [])
    last_fb = max((i for i, b in enumerate(blocks) if getattr(b, "type", None) == "fallback"), default=-1)
    return "".join(b.text for b in blocks[last_fb + 1:] if getattr(b, "type", None) == "text")


GEMINI_DEFAULT_MODEL = "gemini-3.5-flash-lite"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
GEMINI_TIMEOUT = 20.0


def provider():
    """'gemini' | 'claude' | 'template'. CAPTIONS_PROVIDER forces one; otherwise the first key found."""
    forced = os.environ.get("CAPTIONS_PROVIDER", "").strip().lower()
    has_gemini = bool(os.environ.get("GEMINI_API_KEY"))
    has_claude = client is not None and bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"))
    if forced == "gemini":
        return "gemini" if has_gemini else "template"
    if forced == "claude":
        return "claude" if has_claude else "template"
    if forced == "template":
        return "template"
    return "gemini" if has_gemini else ("claude" if has_claude else "template")


def _gemini_items(prompt):
    """One Gemini generateContent call with JSON-schema output. Returns the raw items or None."""
    model = os.environ.get("GEMINI_MODEL") or GEMINI_DEFAULT_MODEL
    r = httpx.post(GEMINI_URL.format(model=model), timeout=GEMINI_TIMEOUT,
                   headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
                   json={"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                         "generationConfig": {"responseMimeType": "application/json",
                                              "responseJsonSchema": SCHEMA, "temperature": 0.9}})
    if r.status_code != 200:
        log.warning("captions: gemini HTTP %s", r.status_code)
        return None
    cands = r.json().get("candidates") or []
    if not cands or cands[0].get("finishReason") != "STOP":   # SAFETY, MAX_TOKENS, ...: don't trust it
        log.warning("captions: gemini finishReason=%s", cands[0].get("finishReason") if cands else None)
        return None
    text = "".join(p.get("text", "") for p in (cands[0].get("content") or {}).get("parts") or [])
    return json.loads(text).get("items")


def _claude_items(prompt):
    resp = client.beta.messages.create(
        model=MODEL, max_tokens=4000,
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",   # refusal => other model, same call
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user", "content": prompt}],
    )
    if resp.stop_reason != "end_turn":   # refusal, max_tokens, ...: output can't be trusted
        log.warning("captions: stop_reason=%s, using templates", resp.stop_reason)
        return None
    return json.loads(_final_text(resp)).get("items")


def make(track, hook_ids):
    """Never raises: any problem returns the Romanian templates so the demo never waits on the network."""
    try:
        hook_ids = _unique(hook_ids or [])
        which = provider()
        if which == "template":
            return template(track, hook_ids)
        hooks = [h for h in track["hooks"] if h["hook_id"] in hook_ids]
        prompt = (
            "Scrii texte pentru clipuri TikTok/Reels de 9–15 secunde care promovează o piesă nouă.\n"
            f"Piesa: {track['title']}, {track['bpm']} BPM. Note de la artist: {track.get('notes') or 'fără'}.\n"
            f"Hook-uri: {json.dumps([{k: h.get(k) for k in ('hook_id', 'label', 'start_sec')} for h in hooks], ensure_ascii=False)}\n"
            "Pentru FIECARE hook și FIECARE stil (lyric, punch, pov) dă un obiect cu: caption (3–8 cuvinte, "
            "în română cu diacritice, fără emoji, fără #, pe un singur rând, textul ars pe video), "
            "post_text (o propoziție în română), hashtags (max 5, fără #). "
            "Textele pentru hook-uri diferite trebuie să fie diferite. "
            f"Stiluri: {json.dumps(STYLE_HINT, ensure_ascii=False)}. "
            "Nu menționa și nu imita niciun artist real, nici numele, vocea sau stilul lui."
        )
        raw = _gemini_items(prompt) if which == "gemini" else _claude_items(prompt)
        items = _sanitize(raw, hook_ids) if raw is not None else None
        if items is None:
            log.warning("captions: no usable %s output, using templates", which)
            return template(track, hook_ids)
        return items
    except Exception as e:   # the demo must not depend on the network
        log.warning("captions: %s, using templates", type(e).__name__)
        try:
            return template(track, hook_ids)
        except Exception:   # malformed track: still give every hook a caption
            return template({}, hook_ids)
