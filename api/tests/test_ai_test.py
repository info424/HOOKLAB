"""Hidden AI test routes (v2 block T): GET /api/ai and POST /api/ai/test. No real LLM call is ever made."""
import pytest
from fastapi.testclient import TestClient

from app import captions, main, rubric

client = TestClient(main.app)


@pytest.fixture(autouse=True)
def fresh_state(monkeypatch):
    monkeypatch.setitem(main._AI_TEST, "at", None)
    monkeypatch.setitem(main._AI_TEST, "last", None)


def check_side(side):
    assert side["points"] == sum(c["points"] for c in side["criteria"]) <= 20
    assert [c["key"] for c in side["criteria"]] == rubric.KEYS
    assert isinstance(side["reason"], str)


def test_status_without_key():
    r = client.get("/api/ai")
    assert r.status_code == 200
    d = r.json()
    mem = d.pop("mem_mb")
    assert d == {"provider": "template", "model": None, "scoring": "rules", "last": None}
    assert set(mem) == {"process", "used", "peak", "limit"}
    assert all(v is None or (isinstance(v, int) and v >= 0) for v in mem.values())


def test_test_without_key_reports_rules_only():
    r = client.post("/api/ai/test", json={"caption": "Ai trăit și tu seara asta?"})
    d = r.json()
    assert r.status_code == 200 and d["ok"] is False and d["ai"] is None and d["latency_ms"] is None
    assert d["caption"] == "Ai trăit și tu seara asta?" and "Gemini" in d["message"]
    check_side(d["rules"])


def test_default_caption_and_bad_bodies():
    assert client.post("/api/ai/test").json()["caption"] == main.AI_TEST_CAPTION
    for body in ({"caption": ""}, {"caption": "x" * 121}, {"caption": 5}, [1]):
        r = client.post("/api/ai/test", json=body)
        assert r.status_code == 400 and r.json()["error"]["code"] == "PIPELINE_FAILED"
    r = client.post("/api/ai/test", content=b"{not json", headers={"content-type": "application/json"})
    assert r.status_code == 400


def test_live_path_ok_then_rate_limited(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    calls = []

    def fake_scores(batch, timeout=None):
        calls.append((batch, timeout))
        captions.LAST_GEMINI["status"] = "ok"
        return {0: ({k: 1.0 for k in rubric.KEYS}, "Text foarte bun.")}

    monkeypatch.setattr(captions, "_gemini_scores", fake_scores)
    st = client.get("/api/ai").json()
    assert st["provider"] == "gemini" and st["scoring"] == "ai" and st["model"] == captions.GEMINI_DEFAULT_MODEL
    d = client.post("/api/ai/test", json={"caption": "Când intră refrenul"}).json()
    assert d["ok"] is True and d["ai"]["points"] == 20 and d["ai"]["reason"] == "Text foarte bun."
    assert isinstance(d["latency_ms"], int) and calls[0][1] == main.EDIT_SCORE_TIMEOUT
    check_side(d["ai"])
    check_side(d["rules"])
    assert client.get("/api/ai").json()["last"]["ok"] is True
    r = client.post("/api/ai/test", json={"caption": "Când intră refrenul"})   # too soon: no second live call
    assert r.status_code == 409 and r.json()["error"]["code"] == "NOT_READY" and len(calls) == 1


@pytest.mark.parametrize("failure, needle", [("HTTP 429", "HTTP 429"), (RuntimeError("boom"), "RuntimeError")])
def test_live_path_failure_is_reported_not_raised(monkeypatch, failure, needle):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    def fake_scores(batch, timeout=None):
        if isinstance(failure, Exception):
            raise failure
        captions.LAST_GEMINI["status"] = failure
        return {}

    monkeypatch.setattr(captions, "_gemini_scores", fake_scores)
    r = client.post("/api/ai/test", json={"caption": "Când intră refrenul"})
    d = r.json()
    assert r.status_code == 200 and d["ok"] is False and d["ai"] is None and needle in d["message"]
    check_side(d["rules"])
    assert "test-key" not in r.text
