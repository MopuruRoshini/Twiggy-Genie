"""Unit tests for shared Gemini RPM rate limiter & HTTP 429 retry policy."""
from types import SimpleNamespace
from unittest.mock import MagicMock

from app.config import get_settings
from app.database.session import SessionLocal
from app.models.entities import User
from app.services import agent as agent_service
from app.services import gemini_rate_limit as rl


class _FakeAPIError(Exception):
    def __init__(self, code: int, message: str, headers=None):
        super().__init__(message)
        self.code = code
        self.response = SimpleNamespace(status_code=code, headers=headers or {})


def test_retry_delay_parsing():
    e1 = _FakeAPIError(429, "Please retry in 16.727678099s.")
    assert rl.extract_retry_delay_seconds(e1) == 16.727678099
    assert rl.compute_backoff_seconds(e1, 0) == 17.73

    e2 = _FakeAPIError(429, "details: [{'retryDelay': '22s'}]")
    assert rl.extract_retry_delay_seconds(e2) == 22.0

    e3 = _FakeAPIError(429, "rate limited", headers={"Retry-After": "9"})
    assert rl.extract_retry_delay_seconds(e3) == 9.0

    e4 = _FakeAPIError(429, "generic resource exhausted")
    assert rl.extract_retry_delay_seconds(e4) is None
    assert rl.compute_backoff_seconds(e4, 0, base_seconds=5.0) == 5.0
    assert rl.compute_backoff_seconds(e4, 1, base_seconds=5.0) == 10.0


def test_error_classification_non_retryable_vs_rate_limit():
    assert rl.is_rate_limit_error(_FakeAPIError(429, "RESOURCE_EXHAUSTED"))
    assert not rl.is_non_retryable_error(_FakeAPIError(429, "RESOURCE_EXHAUSTED"))

    daily = _FakeAPIError(429, "GenerateRequestsPerDayPerProjectPerModel-FreeTier exceeded")
    assert rl.is_daily_quota_error(daily)
    assert rl.is_non_retryable_error(daily)

    for code, msg in [(400, "INVALID_ARGUMENT"), (401, "UNAUTHENTICATED"), (403, "PERMISSION_DENIED"), (404, "NOT_FOUND")]:
        err = _FakeAPIError(code, msg)
        assert rl.is_non_retryable_error(err)


def test_agent_retries_429_without_non_streaming_double_call(client, monkeypatch):
    r = client.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Bengaluru"})
    uid = client.get("/api/auth/me", headers={"Authorization": f"Bearer {r.json()['token']}"}).json()["id"]

    monkeypatch.setenv("GEMINI_API_KEY", "fake-test-key-intercepted")
    monkeypatch.setenv("GEMINI_MAX_RETRIES", "2")
    monkeypatch.setenv("GEMINI_RPM_LIMIT", "0")
    get_settings.cache_clear()
    monkeypatch.setattr(agent_service.time, "sleep", lambda _: None)

    calls = {"stream": 0, "sync": 0}

    def fake_stream(model, contents, config):
        calls["stream"] += 1
        if calls["stream"] == 1:
            raise _FakeAPIError(429, "429 RESOURCE_EXHAUSTED Please retry in 2s.")
        part = SimpleNamespace(function_call=None, text="Hello from retry!")
        chunk = SimpleNamespace(candidates=[SimpleNamespace(content=SimpleNamespace(parts=[part]))], usage_metadata=None)
        return iter([chunk])

    def fake_sync(model, contents, config):
        calls["sync"] += 1
        raise AssertionError("Must NOT fall back to non-streaming on HTTP 429!")

    fake_client = MagicMock()
    fake_client.models.generate_content_stream.side_effect = fake_stream
    fake_client.models.generate_content.side_effect = fake_sync
    import google.genai as genai_mod
    monkeypatch.setattr(genai_mod, "Client", lambda api_key: fake_client)

    with SessionLocal() as db:
        u = db.query(User).filter(User.id == uid).first()
        evts = list(agent_service.run_agent_turn_events(db, u, "hi"))

    asst = next((e["data"] for e in evts if e["event"] == "assistant"), None)
    assert asst is not None
    assert asst["text"] == "Hello from retry!"
    assert asst["metrics"]["retries"] == 1
    assert calls["stream"] == 2
    assert calls["sync"] == 0
    get_settings.cache_clear()


def test_agent_does_not_retry_401_auth_error(client, monkeypatch):
    r = client.post("/api/eval/token", json={"diet": "veg", "allergens": [], "city": "Bengaluru"})
    uid = client.get("/api/auth/me", headers={"Authorization": f"Bearer {r.json()['token']}"}).json()["id"]

    monkeypatch.setenv("GEMINI_API_KEY", "fake-test-key-intercepted")
    monkeypatch.setenv("GEMINI_MAX_RETRIES", "3")
    monkeypatch.setenv("GEMINI_RPM_LIMIT", "0")
    get_settings.cache_clear()

    calls = {"stream": 0}

    def fake_stream(model, contents, config):
        calls["stream"] += 1
        raise _FakeAPIError(401, "UNAUTHENTICATED invalid API key")

    fake_client = MagicMock()
    fake_client.models.generate_content_stream.side_effect = fake_stream
    import google.genai as genai_mod
    monkeypatch.setattr(genai_mod, "Client", lambda api_key: fake_client)

    with SessionLocal() as db:
        u = db.query(User).filter(User.id == uid).first()
        evts = list(agent_service.run_agent_turn_events(db, u, "hi"))

    err = next((e["data"] for e in evts if e["event"] == "error"), None)
    assert err is not None
    assert err["code"] == "AI_SERVICE_ERROR"
    assert calls["stream"] == 1
    get_settings.cache_clear()
