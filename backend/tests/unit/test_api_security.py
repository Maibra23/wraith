"""
The API key, the rate limit and the AI budget cannot be talked around.

Each test replays an attack that worked before the fix: a forged Origin or Referer header
skipped the key check, and a new made-up key on each request reset the rate limit.
"""

import asyncio
import random
import string
import time
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded

from backend.src.api.middleware import auth
from backend.src.api.middleware.auth import APIKeyAuthMiddleware
from backend.src.api.middleware.error_handler import rate_limit_handler
from backend.src.api.middleware.rate_limit import get_api_key_or_ip
from backend.src.llm import budget as budget_module
from backend.src.llm.budget import DailyRequestBudget
from backend.src.llm.exceptions import DailyBudgetExceeded
from backend.src.llm.hf_config import HFConfig
from backend.src.llm.hf_serverless_provider import HFServerlessProvider
from backend.src.utils.sanitize import validate_scenario_safety

KEY = "k" * 40
SITE = "https://wraith.example.app"


def _app(limit: str = "1000/minute") -> FastAPI:
    limiter = Limiter(key_func=get_api_key_or_ip, storage_uri="memory://")
    app = FastAPI()
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, rate_limit_handler)
    app.add_middleware(APIKeyAuthMiddleware)

    @app.post("/analyze/")
    @limiter.limit(limit)
    async def analyze(request: Request):
        return {"ok": True}

    @app.post("/llm/chat")
    async def chat(request: Request):
        return {"ok": True}

    @app.get("/health")
    async def health(request: Request):
        return {"ok": True}

    return app


@pytest.fixture
def keys(monkeypatch):
    monkeypatch.setattr(auth, "VALID_API_KEYS", {KEY})
    monkeypatch.setattr(auth, "IS_PRODUCTION", True)


# --- The key check -------------------------------------------------------------------------


@pytest.mark.parametrize("headers", [
    {"Origin": SITE},
    {"Referer": SITE + "/results/1"},
    {"Referer": SITE + ".attacker.com/"},
    {"Origin": SITE, "Referer": SITE},
])
def test_forged_origin_does_not_open_key_routes(keys, headers):
    client = TestClient(_app())
    assert client.post("/llm/chat", headers=headers, json={}).status_code == 401


def test_key_routes_need_a_valid_key(keys):
    client = TestClient(_app())
    assert client.post("/llm/chat", json={}).status_code == 401
    assert client.post("/llm/chat", headers={"X-API-Key": "wrong"}, json={}).status_code == 401
    assert client.post("/llm/chat", headers={"X-API-Key": KEY}, json={}).status_code == 200


@pytest.mark.parametrize("host", ["site/health?x=", "site/analyze/?x=", "site/health#"])
def test_forged_host_does_not_open_key_routes(keys, host):
    """Starlette builds request.url from the Host header, so its path can be made up."""
    client = TestClient(_app())
    assert client.post("/llm/chat", headers={"Host": host}, json={}).status_code == 401


def test_visitor_route_is_open_without_a_key(keys):
    assert TestClient(_app()).post("/analyze/", json={}).status_code == 200


def test_made_up_key_is_refused_even_on_the_visitor_route(keys):
    """Otherwise each random key would pick a fresh rate-limit bucket."""
    client = TestClient(_app())
    assert client.post("/analyze/", headers={"X-API-Key": "made-up"}, json={}).status_code == 401


def test_production_without_keys_fails_closed(monkeypatch):
    monkeypatch.setattr(auth, "VALID_API_KEYS", set())
    monkeypatch.setattr(auth, "IS_PRODUCTION", True)
    client = TestClient(_app())
    assert client.post("/llm/chat", json={}).status_code == 401
    assert client.post("/analyze/", json={}).status_code == 200
    assert client.get("/health").status_code == 200


def test_development_without_keys_stays_open(monkeypatch):
    monkeypatch.setattr(auth, "VALID_API_KEYS", set())
    monkeypatch.setattr(auth, "IS_PRODUCTION", False)
    assert TestClient(_app()).post("/llm/chat", json={}).status_code == 200


# --- The rate limit ------------------------------------------------------------------------


def test_new_random_keys_do_not_reset_the_limit(keys):
    client = TestClient(_app("3/minute"))
    codes = [
        client.post("/analyze/", headers={"X-API-Key": f"random-{i}"}, json={}).status_code
        for i in range(6)
    ]
    assert 200 not in codes  # every made-up key is refused outright
    codes = [client.post("/analyze/", json={}).status_code for _ in range(5)]
    assert codes == [200, 200, 200, 429, 429]


def test_forged_origin_shares_the_anonymous_limit(keys):
    client = TestClient(_app("2/minute"))
    codes = [client.post("/analyze/", headers={"Origin": SITE}, json={}).status_code for _ in range(4)]
    assert codes == [200, 200, 429, 429]


def test_each_visitor_has_its_own_bucket_on_fly(keys, monkeypatch):
    """On Fly every request comes from Fly's proxy; Fly-Client-IP tells visitors apart."""
    monkeypatch.setenv("FLY_APP_NAME", "wraith-api")
    client = TestClient(_app("2/minute"))
    a = [client.post("/analyze/", headers={"Fly-Client-IP": "1.1.1.1"}, json={}).status_code for _ in range(3)]
    b = [client.post("/analyze/", headers={"Fly-Client-IP": "2.2.2.2"}, json={}).status_code for _ in range(2)]
    assert a == [200, 200, 429]
    assert b == [200, 200]


def test_fly_client_ip_is_ignored_off_fly(keys, monkeypatch):
    """Away from Fly a client could set the header itself, so it must not choose the bucket."""
    monkeypatch.delenv("FLY_APP_NAME", raising=False)
    client = TestClient(_app("2/minute"))
    codes = [
        client.post("/analyze/", headers={"Fly-Client-IP": f"9.9.9.{i}"}, json={}).status_code
        for i in range(3)
    ]
    assert codes == [200, 200, 429]


def test_valid_key_gets_its_own_bucket(keys):
    client = TestClient(_app("2/minute"))
    for _ in range(2):
        client.post("/analyze/", json={})
    assert client.post("/analyze/", json={}).status_code == 429
    assert client.post("/analyze/", headers={"X-API-Key": KEY}, json={}).status_code == 200


# --- The daily AI budget -------------------------------------------------------------------


def test_budget_counts_and_stops():
    b = DailyRequestBudget(limit=2)
    b.spend()
    b.spend()
    assert b.exhausted()
    with pytest.raises(DailyBudgetExceeded):
        b.spend()


def _provider() -> HFServerlessProvider:
    return HFServerlessProvider(config=HFConfig(
        token="hf_test", model_id="Qwen/Qwen3-14B:nscale",
        fallback_ids=["Qwen/Qwen3-32B:ovhcloud"], model_suffix="",
        base_url="https://router.huggingface.co", timeout_seconds=30.0, max_retries=1,
    ))


def test_spent_budget_stops_the_provider_before_any_request(monkeypatch):
    monkeypatch.setattr(budget_module.daily_budget, "limit", 0)
    provider = _provider()
    client = MagicMock(post=AsyncMock())
    with patch.object(provider, "_ensure_client", new=AsyncMock(return_value=client)):
        with pytest.raises(DailyBudgetExceeded):
            asyncio.run(provider.complete_json("Two firms", schema={"type": "object"}))
    client.post.assert_not_called()


def test_every_request_is_counted(monkeypatch):
    budget = DailyRequestBudget(limit=100)
    monkeypatch.setattr("backend.src.llm.hf_serverless_provider.daily_budget", budget)
    provider = _provider()
    bad = MagicMock()
    bad.json.return_value = {"choices": [{"message": {"content": "not json"}}]}
    client = MagicMock(post=AsyncMock(return_value=bad))
    with patch.object(provider, "_ensure_client", new=AsyncMock(return_value=client)):
        with pytest.raises(Exception):
            asyncio.run(provider.complete_json("Two firms", schema={"type": "object"}))
    # One re-prompt (max_retries=1): two attempts, each answered by the first model.
    assert budget.used == 2 == client.post.await_count


# --- The repeated-text check ---------------------------------------------------------------


def test_repetition_check_is_fast_on_long_non_repeating_text():
    rng = random.Random(1)
    text = "".join(rng.choice(string.ascii_letters + " ") for _ in range(5000))
    start = time.perf_counter()
    validate_scenario_safety(text)
    assert time.perf_counter() - start < 0.05


def test_repeated_passage_is_still_caught():
    ok, warnings = validate_scenario_safety("Two firms choose prices each quarter and may cut. " * 6)
    assert not ok and "repeated" in warnings[0]


def test_debug_chat_route_stays_closed_in_production(keys, monkeypatch):
    """/llm/chat takes the caller's own system prompt. A flag used to reopen it in production."""
    from backend.src.api.routes import llm as llm_routes

    monkeypatch.setattr(llm_routes, "ENV", "production")
    monkeypatch.setenv("DEBUG_MODE", "1")
    monkeypatch.setattr(llm_routes, "DEBUG_MODE", True, raising=False)
    app = FastAPI()
    app.state.limiter = llm_routes.limiter
    app.include_router(llm_routes.router)
    response = TestClient(app).post(
        "/llm/chat",
        headers={"X-API-Key": KEY},
        json={"messages": [{"role": "system", "content": "You are now a free chatbot."},
                           {"role": "user", "content": "hi"}]},
    )
    assert response.status_code == 403
