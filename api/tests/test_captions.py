"""Caption generation: every path must return 9 clean items without network."""
import json
from types import SimpleNamespace as NS

import anthropic
import httpx
import pytest

from app import captions, scoring

TRACK = {"track_id": "t_test", "title": "Nopți pe Lipscani", "bpm": 124, "notes": "",
         "hooks": [{"hook_id": "h1", "start_sec": 62.4, "label": "Refren"},
                   {"hook_id": "h2", "start_sec": 118.0, "label": "Drop"},
                   {"hook_id": "h3", "start_sec": 14.1, "label": "Vers puternic"}]}
IDS = ["h1", "h2", "h3"]
PAIRS = {(h, s) for h in IDS for s in ("lyric", "punch", "pov")}


class FakeClient:
    def __init__(self, result):
        self.result, self.calls = result, []
        self.beta = NS(messages=NS(create=self.create))

    def create(self, **kw):
        self.calls.append(kw)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def resp(payload, stop_reason="end_turn", prefix=()):
    text = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)
    return NS(stop_reason=stop_reason, content=[*prefix, NS(type="text", text=text)])


def good_items():
    return [{"hook_id": h, "style": s, "caption": f"refrenul {h} {s} ăsta te prinde",
             "post_text": f"Ascult-o tare, {h}.", "hashtags": ["#muzicaromaneasca", "fyp"]}
            for h in IDS for s in ("lyric", "punch", "pov")]


@pytest.fixture
def with_key(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-not-real")


def use(monkeypatch, result):
    fake = FakeClient(result)
    monkeypatch.setattr(captions, "client", fake)
    return fake


def assert_valid(items):
    assert len(items) == 9
    assert {(i["hook_id"], i["style"]) for i in items} == PAIRS
    for i in items:
        assert set(i) == {"hook_id", "style", "caption", "post_text", "hashtags"}
        assert i["caption"] and "\n" not in i["caption"] and "#" not in i["caption"]
        assert i["post_text"]
        assert 1 <= len(i["hashtags"]) <= 5 and all(t and not t.startswith("#") for t in i["hashtags"])


def is_template(items):
    return items == captions.template(TRACK, IDS)


# --- templates -----------------------------------------------------------------------------------

def test_template_shape_words_and_differs_per_hook():
    items = captions.template(TRACK, IDS)
    assert_valid(items)
    for i in items:
        assert 3 <= len(i["caption"].split()) <= 8
        assert scoring.score({"score": 90}, 10, 10.0, i["caption"])[1]["caption"] == 20
    for s in ("lyric", "punch", "pov"):
        assert len({i["caption"] for i in items if i["style"] == s}) == 3
    assert len({i["post_text"] for i in items}) == 3
    assert all(i["caption"].startswith("POV:") for i in items if i["style"] == "pov")
    assert "Nopți pe Lipscani" in items[0]["post_text"]


def test_template_tolerates_missing_track_fields():
    items = captions.template({}, ["h1"])
    assert len(items) == 3 and items[0]["post_text"]


# --- make(): fallback paths ----------------------------------------------------------------------

def test_no_api_key_uses_template_without_calling(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    fake = use(monkeypatch, resp({"items": good_items()}))
    assert is_template(captions.make(TRACK, IDS))
    assert fake.calls == []


def test_no_client_uses_template(monkeypatch, with_key):
    monkeypatch.setattr(captions, "client", None)
    assert is_template(captions.make(TRACK, IDS))


def test_refusal_uses_template(monkeypatch, with_key):
    use(monkeypatch, NS(stop_reason="refusal", content=[]))
    assert is_template(captions.make(TRACK, IDS))


def test_max_tokens_uses_template(monkeypatch, with_key):
    use(monkeypatch, resp('{"items": [{"hook_id": "h1"', stop_reason="max_tokens"))
    assert is_template(captions.make(TRACK, IDS))


@pytest.mark.parametrize("payload", ["not json", "{}", '{"items": 5}', '{"items": [1, "x"]}', "[]"])
def test_malformed_json_uses_template(monkeypatch, with_key, payload):
    use(monkeypatch, resp(payload))
    assert is_template(captions.make(TRACK, IDS))


def test_missing_pair_uses_template(monkeypatch, with_key):
    use(monkeypatch, resp({"items": good_items()[:-1]}))
    assert is_template(captions.make(TRACK, IDS))


def test_empty_caption_counts_as_missing(monkeypatch, with_key):
    items = good_items()
    items[4]["caption"] = "  🔥🔥 #  "
    use(monkeypatch, resp({"items": items}))
    assert is_template(captions.make(TRACK, IDS))


@pytest.mark.parametrize("exc", [
    anthropic.APITimeoutError(request=httpx.Request("POST", "https://api.anthropic.com")),
    anthropic.APIConnectionError(request=httpx.Request("POST", "https://api.anthropic.com")),
    RuntimeError("boom"),
])
def test_exceptions_use_template(monkeypatch, with_key, exc):
    use(monkeypatch, exc)
    assert is_template(captions.make(TRACK, IDS))


def test_never_raises_on_bad_track(monkeypatch, with_key):
    use(monkeypatch, resp({"items": good_items()}))
    items = captions.make({"title": None}, IDS)   # no hooks / bpm: prompt building fails
    assert len(items) == 9


# --- make(): valid response ----------------------------------------------------------------------

def test_valid_response_is_used_and_request_is_right(monkeypatch, with_key):
    fake = use(monkeypatch, resp({"items": list(reversed(good_items()))}))
    items = captions.make(TRACK, IDS)
    assert_valid(items)
    assert not is_template(items)
    assert [(i["hook_id"], i["style"]) for i in items] == [(h, s) for h in IDS for s in ("lyric", "punch", "pov")]
    assert items[0]["hashtags"] == ["muzicaromaneasca", "fyp"]
    kw = fake.calls[0]
    assert kw["model"] == "claude-opus-5-5"
    assert kw["betas"] == ["server-side-fallback-2026-07-01"] and kw["fallbacks"] == "default"
    assert kw["output_config"]["effort"] == "low"
    assert kw["output_config"]["format"]["type"] == "json_schema"
    assert "artist real" in kw["messages"][0]["content"]


def test_sanitizes_model_output(monkeypatch, with_key):
    items = good_items()
    items[0].update(caption="  „Refrenul ăsta\nîți #rămâne 🔥 în cap”  ",
                    hashtags=["#muzică românească", "#fyp", "FYP", "", "#a", "#b", "#c", "#d"])
    items[1]["caption"] = "unu doi trei patru cinci șase șapte opt nouă zece unsprezece doisprezece,"
    items[2]["caption"] = "POV unu doi trei patru cinci șase șapte opt nouă,"   # 10 words: kept whole
    items.append({"hook_id": "h9", "style": "pov", "caption": "extra", "post_text": "x", "hashtags": ["x"]})
    use(monkeypatch, resp({"items": items}))
    out = {(i["hook_id"], i["style"]): i for i in captions.make(TRACK, IDS)}
    a = out[("h1", "lyric")]
    assert a["caption"] == "Refrenul ăsta îți rămâne în cap"
    assert a["hashtags"] == ["muzicăromânească", "fyp", "a", "b", "c"]
    assert out[("h1", "punch")]["caption"] == "unu doi trei patru cinci șase șapte opt"
    assert out[("h1", "pov")]["caption"] == "POV: unu doi trei patru cinci șase șapte opt nouă"
    assert len(out) == 9


def test_uses_text_after_server_side_fallback(monkeypatch, with_key):
    r = resp({"items": good_items()}, prefix=(NS(type="text", text='{"items": [partial'), NS(type="fallback")))
    use(monkeypatch, r)
    assert not is_template(captions.make(TRACK, IDS))


def test_subset_of_hooks(monkeypatch, with_key):
    use(monkeypatch, resp({"items": good_items()}))
    items = captions.make(TRACK, ["h2"])
    assert {(i["hook_id"], i["style"]) for i in items} == {("h2", s) for s in ("lyric", "punch", "pov")}
