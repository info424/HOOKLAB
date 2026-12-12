"""Gemini provider for captions: provider choice, request shape, fallbacks. No network."""
import json

import httpx
import pytest

from app import captions

TRACK = {"title": "SOS", "bpm": 124, "notes": "", "hooks": [
    {"hook_id": h, "label": "Refren", "start_sec": s} for h, s in (("h1", 10.0), ("h2", 40.0), ("h3", 70.0))]}
HOOKS = ["h1", "h2", "h3"]


def good_items():
    return [{"hook_id": h, "style": s, "caption": f"text bun pentru {h} {s}",
             "post_text": "Ascult-o tare.", "hashtags": ["#fyp", "muzica"]}
            for h in HOOKS for s in captions.STYLES]


class FakeResp:
    def __init__(self, status=200, body=None):
        self.status_code, self._body = status, body or {}

    def json(self):
        return self._body


def gemini_body(items, finish="STOP"):
    return {"candidates": [{"finishReason": finish,
                            "content": {"parts": [{"text": json.dumps({"items": items}, ensure_ascii=False)}]}}]}


@pytest.fixture
def gemini_key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")


def fake_post(monkeypatch, result):
    calls = []

    def post(url, **kw):
        calls.append((url, kw))
        if isinstance(result, Exception):
            raise result
        return result
    monkeypatch.setattr(captions.httpx, "post", post)
    return calls


def is_template(items):
    return items == captions.template(TRACK, HOOKS)


def test_provider_choice(monkeypatch):
    assert captions.provider() == "template"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    assert captions.provider() == "claude"
    monkeypatch.setenv("GEMINI_API_KEY", "y")
    assert captions.provider() == "gemini"           # Gemini preferred when both keys exist
    monkeypatch.setenv("CAPTIONS_PROVIDER", "claude")
    assert captions.provider() == "claude"
    monkeypatch.setenv("CAPTIONS_PROVIDER", "template")
    assert captions.provider() == "template"
    monkeypatch.delenv("GEMINI_API_KEY")
    monkeypatch.setenv("CAPTIONS_PROVIDER", "gemini")
    assert captions.provider() == "template"         # forced but no key: never call without a key


def test_valid_gemini_response_is_used_and_request_is_right(monkeypatch, gemini_key):
    monkeypatch.setenv("GEMINI_MODEL", "gemini-test")
    calls = fake_post(monkeypatch, FakeResp(200, gemini_body(good_items())))
    items = captions.make(TRACK, HOOKS)
    assert not is_template(items) and len(items) == 9
    assert items[0]["hashtags"] == ["fyp", "muzica"]   # sanitized like Claude output
    url, kw = calls[0]
    assert "models/gemini-test:generateContent" in url
    assert kw["headers"]["x-goog-api-key"] == "test-key"
    gen = kw["json"]["generationConfig"]
    assert gen["responseMimeType"] == "application/json" and gen["responseJsonSchema"] == captions.SCHEMA
    assert "Nu menționa și nu imita niciun artist real" in kw["json"]["contents"][0]["parts"][0]["text"]
    assert kw["timeout"] == captions.GEMINI_TIMEOUT


@pytest.mark.parametrize("result", [
    FakeResp(429, {"error": {"message": "quota"}}),
    FakeResp(404, {"error": {"message": "no model"}}),
    FakeResp(200, gemini_body(good_items(), finish="SAFETY")),
    FakeResp(200, gemini_body(good_items(), finish="MAX_TOKENS")),
    FakeResp(200, {"candidates": []}),
    FakeResp(200, {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": "not json"}]}}]}),
    FakeResp(200, gemini_body(good_items()[:5])),     # missing pairs
    httpx.ReadTimeout("slow"),
    httpx.ConnectError("offline"),
])
def test_gemini_problems_fall_back_to_templates(monkeypatch, gemini_key, result):
    fake_post(monkeypatch, result)
    assert is_template(captions.make(TRACK, HOOKS))


def test_no_key_never_calls_gemini(monkeypatch):
    calls = fake_post(monkeypatch, FakeResp(200, gemini_body(good_items())))
    assert is_template(captions.make(TRACK, HOOKS)) and calls == []


def test_env_file_loader(tmp_path, monkeypatch):
    from app import config
    monkeypatch.delenv("HOOKLAB_TEST_A", raising=False)
    monkeypatch.setenv("HOOKLAB_TEST_B", "from-env")
    f = tmp_path / ".env"
    f.write_text("# comment\nHOOKLAB_TEST_A='quoted'\nHOOKLAB_TEST_B=from-file\nEMPTY=\nnot a line\n")
    config.load_env(f)
    import os
    assert os.environ["HOOKLAB_TEST_A"] == "quoted"
    assert os.environ["HOOKLAB_TEST_B"] == "from-env"   # real env wins over .env
    assert "EMPTY" not in os.environ
    monkeypatch.delenv("HOOKLAB_TEST_A")


def test_pov_caption_gets_colon(monkeypatch, gemini_key):
    items = good_items()
    for it in items:
        if it["style"] == "pov":
            it["caption"] = "pov asculți piesa în mașină"
    fake_post(monkeypatch, FakeResp(200, gemini_body(items)))
    out = captions.make(TRACK, HOOKS)
    assert all(i["caption"].startswith("POV: asculți") for i in out if i["style"] == "pov")
    assert all(not i["caption"].startswith("POV") for i in out if i["style"] != "pov")
