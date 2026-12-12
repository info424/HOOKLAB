import pytest

LLM_ENV = ("GEMINI_API_KEY", "GEMINI_MODEL", "CAPTIONS_PROVIDER", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")


@pytest.fixture(autouse=True)
def no_real_llm_keys(monkeypatch):
    """api/.env may hold real keys; tests never call a real LLM unless they set a key themselves."""
    for k in LLM_ENV:
        monkeypatch.delenv(k, raising=False)
