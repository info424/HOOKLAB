"""Smoke tests: keep the contract honest. Run from api/: python -m pytest -q"""
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def assert_error_shape(r, status, code):
    assert r.status_code == status
    body = r.json()
    assert set(body) == {"error"}
    assert body["error"]["code"] == code
    assert isinstance(body["error"]["message"], str) and body["error"]["message"]


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_unknown_route_uses_error_shape():
    assert_error_shape(client.get("/api/nope"), 404, "NOT_FOUND")


def test_cors_allows_vercel_preview_and_blocks_others():
    ok = "https://hooklab-git-david-mock-matrix.vercel.app"
    r = client.get("/api/health", headers={"Origin": ok})
    assert r.headers.get("access-control-allow-origin") == ok
    r = client.get("/api/health", headers={"Origin": "https://evil.example.com"})
    assert "access-control-allow-origin" not in r.headers
