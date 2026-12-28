"""Unit tests for HuggingFace serverless provider (no network, mocked httpx)."""

from __future__ import annotations

import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from backend.src.llm.hf_config import HFConfig
from backend.src.llm.hf_serverless_provider import (
    HFServerlessProvider,
    _extract_json,
    _strip_think_tags,
    _thinking_controls,
)


def _run(coro):
    return asyncio.run(coro)


def test_strip_think_tags():
    assert _strip_think_tags("hello") == "hello"
    assert _strip_think_tags("<think>reasoning</think>\nanswer") == "answer"
    assert _strip_think_tags("<think>only</think>") == ""


def test_extract_json():
    assert _extract_json('{"a": 1}') == {"a": 1}
    assert _extract_json('<think>\n</think>\n{"b": 2}') == {"b": 2}
    with pytest.raises(json.JSONDecodeError):
        _extract_json("not json")


def test_hf_config_from_env(monkeypatch):
    monkeypatch.setenv("HF_TOKEN", "hf_abc")
    monkeypatch.setenv("HF_MODEL_ID", "Qwen/Qwen3-14B:nscale")
    monkeypatch.setenv("HF_MODEL_FALLBACKS", "Qwen/Qwen3-32B:ovhcloud")
    cfg = HFConfig.from_env()
    assert cfg.token == "hf_abc"
    assert cfg.model_id == "Qwen/Qwen3-14B:nscale"
    assert "Qwen/Qwen3-32B:ovhcloud" in cfg.fallback_ids
    assert cfg.model_chain()[0] == "Qwen/Qwen3-14B:nscale"


def test_no_backup_token_takes_over_after_revocation(monkeypatch):
    """Revoking a leaked token must stop the spending; a backup token would carry on."""
    monkeypatch.setenv("HF_TOKEN", "hf_primary")
    monkeypatch.setenv("HF_TOKEN_FALLBACK", "hf_backup")
    cfg = HFConfig.from_env()
    assert cfg.token == "hf_primary"
    assert "hf_backup" not in repr(cfg)


def test_hf_provider_complete_mocked():
    async def _test():
        config = HFConfig(
            token="hf_test",
            model_id="Qwen/Qwen3-14B:nscale",
            fallback_ids=[],
            model_suffix="",
            base_url="https://router.huggingface.co",
            timeout_seconds=30.0,
            max_retries=2,
        )
        provider = HFServerlessProvider(config=config)
        mock_resp = MagicMock()
        mock_resp.raise_for_status = MagicMock()
        mock_resp.json.return_value = {
            "choices": [{"message": {"content": "Hello"}}]
        }
        mock_post = AsyncMock(return_value=mock_resp)
        with patch.object(provider, "_ensure_client", new_callable=AsyncMock) as mock_ensure:
            mock_client = MagicMock()
            mock_client.post = mock_post
            mock_ensure.return_value = mock_client
            result = await provider.complete("Hi", temperature=0.7, max_tokens=10)
        assert result == "Hello"
        assert provider.active_model == "Qwen/Qwen3-14B:nscale"
        assert provider.is_loaded

    _run(_test())


def test_hf_provider_initialize():
    async def _test():
        config = HFConfig(
            token="hf_ok",
            model_id="Qwen/Qwen3-14B:nscale",
            fallback_ids=[],
            model_suffix="",
            base_url="https://router.huggingface.co",
            timeout_seconds=30.0,
            max_retries=2,
        )
        provider = HFServerlessProvider(config=config)
        ok = await provider.initialize()
        assert ok is True
        assert provider.is_loaded
        config_empty = HFConfig(
            token="",
            model_id="Qwen/Qwen3-14B:nscale",
            fallback_ids=[],
            model_suffix="",
            base_url="https://router.huggingface.co",
            timeout_seconds=30.0,
            max_retries=2,
        )
        provider_empty = HFServerlessProvider(config=config_empty)
        ok_empty = await provider_empty.initialize()
        assert ok_empty is False

    _run(_test())


def test_complete_json_surfaces_provider_http_errors():
    """HTTP failures (e.g. dead provider) must not be masked as invalid JSON."""
    import httpx

    async def _test():
        config = HFConfig(
            token="hf_ok",
            model_id="Qwen/Qwen3-14B:deepinfra",
            fallback_ids=[],
            model_suffix="",
            base_url="https://router.huggingface.co",
            timeout_seconds=30.0,
            max_retries=2,
        )
        provider = HFServerlessProvider(config=config)
        request = httpx.Request("POST", "https://router.huggingface.co/v1/chat/completions")
        error = httpx.HTTPStatusError(
            "410 Gone", request=request, response=httpx.Response(410, request=request)
        )
        with patch.object(provider, "_request", AsyncMock(side_effect=error)) as mock_request:
            with pytest.raises(RuntimeError, match="LLM provider unavailable"):
                await provider.complete_json(prompt="x", schema={"type": "object"})
        assert mock_request.call_count == 1

    _run(_test())


class TestArithmeticInJson:
    """The model sometimes writes its working inside JSON values; those must still parse."""

    def test_arithmetic_values_are_evaluated(self):
        from backend.src.llm.hf_serverless_provider import _extract_json

        raw = '{"payoffs": [{"total": 2, "value": 30000 + 10000 - 5000 * 2}, {"total": 3, "value": (100 - 25) / 3}], "n": -5}'
        data = _extract_json(raw)
        assert data["payoffs"][0]["value"] == 30000
        assert data["payoffs"][1]["value"] == 25
        assert data["n"] == -5

    def test_strings_and_non_arithmetic_untouched(self):
        from backend.src.llm.hf_serverless_provider import _extract_json, _safe_arithmetic

        data = _extract_json('{"date": "2026-10-14", "range": "10-20", "value": 7}')
        assert data == {"date": "2026-10-14", "range": "10-20", "value": 7}
        assert _safe_arithmetic("__import__('os')") is None
        assert _safe_arithmetic("2 ** 1000") is None  # only + - * / are allowed


class TestThinkingControls:
    """Qwen 3.5+ thinks by default and ignores /no_think; it needs the chat-template switch."""

    @pytest.mark.parametrize("model_id", ["Qwen/Qwen3.5-9B:deepinfra", "Qwen/Qwen3.5-9B", "qwen/qwen3.6-27b:x"])
    def test_qwen35_and_later_get_the_switch(self, model_id):
        assert _thinking_controls(model_id) == {"chat_template_kwargs": {"enable_thinking": False}}

    @pytest.mark.parametrize("model_id", [
        "Qwen/Qwen3-Next-80B-A3B-Instruct:deepinfra",
        "Qwen/Qwen3-235B-A22B-Instruct-2507:deepinfra",
        "Qwen/Qwen3-14B:deepinfra",
        "Qwen/Qwen2.5-72B-Instruct",
        "",
    ])
    def test_other_models_get_nothing(self, model_id):
        assert _thinking_controls(model_id) == {}

    def test_fallback_chain_sends_switch_only_to_qwen35(self):
        """Main and backup fail -> the third model answers; only its request carries the switch."""
        chain = ["Qwen/Qwen3-Next-80B-A3B-Instruct:deepinfra",
                 "Qwen/Qwen3-235B-A22B-Instruct-2507:deepinfra",
                 "Qwen/Qwen3.5-9B:deepinfra"]
        config = HFConfig(token="hf_test", model_id=chain[0], fallback_ids=chain[1:],
                          model_suffix="", base_url="https://router.huggingface.co",
                          timeout_seconds=30.0, max_retries=2)
        provider = HFServerlessProvider(config=config)
        payloads = []

        def _post(url, json, **kwargs):
            payloads.append(json)
            resp = MagicMock()
            if json["model"] != chain[2]:
                err_resp = httpx.Response(503, request=httpx.Request("POST", url))
                resp.raise_for_status.side_effect = httpx.HTTPStatusError("down", request=err_resp.request,
                                                                         response=err_resp)
            else:
                resp.json.return_value = {"choices": [{"message": {"content": "ok"}}]}
            return resp

        async def _test():
            with patch.object(provider, "_ensure_client", new_callable=AsyncMock) as ensure:
                client = MagicMock()
                client.post = AsyncMock(side_effect=_post)
                ensure.return_value = client
                return await provider.complete("Hi", max_tokens=10)

        assert _run(_test()) == "ok"
        assert [p["model"] for p in payloads] == chain
        assert ["chat_template_kwargs" in p for p in payloads] == [False, False, True]
        assert provider.active_model == chain[2]


def test_model_chain_is_deepinfra_only(monkeypatch):
    """Project rule: every model in the chain (defaults, fly.toml, .env.example) runs on DeepInfra."""
    import re
    from pathlib import Path

    expected = ["Qwen/Qwen3-Next-80B-A3B-Instruct:deepinfra",
                "Qwen/Qwen3-235B-A22B-Instruct-2507:deepinfra",
                "Qwen/Qwen3.5-9B:deepinfra"]
    monkeypatch.setenv("HF_TOKEN", "hf_abc")
    for key in ("HF_MODEL_ID", "HF_MODEL_FALLBACKS", "HF_MODEL_SUFFIX"):
        monkeypatch.delenv(key, raising=False)
    cfg = HFConfig.from_env()
    assert [cfg.model_id, *cfg.fallback_ids] == expected

    root = Path(__file__).resolve().parents[2]
    for rel in ("backend/fly.toml", ".env.example"):
        text = (root / rel).read_text(encoding="utf-8")
        main = re.search(r'^\s*HF_MODEL_ID\s*=\s*"?([^"\n]+)"?', text, re.M).group(1).strip()
        backups = re.search(r'^\s*HF_MODEL_FALLBACKS\s*=\s*"?([^"\n]+)"?', text, re.M).group(1).strip()
        assert [main, *backups.split(",")] == expected, rel


def _cfg(**overrides) -> HFConfig:
    base = dict(
        token="hf_test",
        model_id="Qwen/A:deepinfra",
        fallback_ids=["Qwen/B:deepinfra", "Qwen/C:deepinfra"],
        model_suffix="",
        base_url="https://router.huggingface.co",
        timeout_seconds=90.0,
        max_retries=2,
    )
    base.update(overrides)
    return HFConfig(**base)


def _ok_response(text: str = "ok") -> MagicMock:
    resp = MagicMock()
    resp.raise_for_status = MagicMock()
    resp.json.return_value = {"choices": [{"message": {"content": text}}]}
    return resp


def _fake_clock(*values: float):
    """Stand-in for the provider's `time` module: returns the given readings, then the last one."""
    readings = list(values)
    fake = MagicMock()
    fake.monotonic.side_effect = lambda: readings.pop(0) if len(readings) > 1 else readings[0]
    return patch("backend.src.llm.hf_serverless_provider.time", fake)


def _status_error(code: int) -> httpx.HTTPStatusError:
    request = httpx.Request("POST", "https://router.huggingface.co/v1/chat/completions")
    return httpx.HTTPStatusError(f"{code}", request=request, response=httpx.Response(code, request=request))


class TestTotalTimeBudget:
    """Suggestion 6: one call can't spend 3 x 90s walking the model chain."""

    def test_config_reads_budget_from_env(self, monkeypatch):
        monkeypatch.setenv("HF_TOTAL_TIMEOUT", "45")
        assert HFConfig.from_env().total_timeout_seconds == 45.0
        monkeypatch.delenv("HF_TOTAL_TIMEOUT")
        assert HFConfig.from_env().total_timeout_seconds == 120.0

    def test_each_model_gets_only_the_time_left(self):
        provider = HFServerlessProvider(config=_cfg(total_timeout_seconds=100.0))
        client = MagicMock()
        client.post = AsyncMock(side_effect=[httpx.ReadTimeout("slow"), _ok_response("hi")])
        with patch.object(provider, "_ensure_client", new_callable=AsyncMock, return_value=client), \
             _fake_clock(0.0, 0.0, 70.0):  # deadline set, model A starts, model B starts
            assert _run(provider.complete("x")) == "hi"
        timeouts = [c.kwargs["timeout"] for c in client.post.call_args_list]
        assert timeouts == [90.0, 30.0]

    def test_chain_stops_when_budget_is_spent(self):
        provider = HFServerlessProvider(config=_cfg(total_timeout_seconds=100.0))
        client = MagicMock()
        client.post = AsyncMock(side_effect=httpx.ReadTimeout("slow"))
        with patch.object(provider, "_ensure_client", new_callable=AsyncMock, return_value=client), \
             _fake_clock(0.0, 0.0, 99.5):
            with pytest.raises(httpx.TimeoutException):
                _run(provider.complete("x"))
        assert client.post.call_count == 1  # models B and C never tried


def _busy_response() -> httpx.Response:
    return httpx.Response(429, request=httpx.Request("POST", "https://router.huggingface.co/v1/chat/completions"))


class TestBusyModel:
    """A 429 passes within seconds: the main model gets a second try before a slower backup answers."""

    def _ask(self, *responses) -> tuple:
        provider = HFServerlessProvider(config=_cfg())
        client = MagicMock()
        client.post = AsyncMock(side_effect=list(responses))
        with patch.object(provider, "_ensure_client", new_callable=AsyncMock, return_value=client),              patch("backend.src.llm.hf_serverless_provider.asyncio.sleep", new_callable=AsyncMock) as sleep:
            answer = _run(provider.complete("x"))
        return answer, [c.kwargs["json"]["model"] for c in client.post.call_args_list], sleep.await_count

    def test_the_main_model_is_tried_twice(self):
        answer, models, waits = self._ask(_busy_response(), _ok_response("hi"))
        assert answer == "hi" and models[0] == models[1] and waits == 1

    def test_the_backup_answers_when_it_stays_busy(self):
        answer, models, waits = self._ask(_busy_response(), _busy_response(), _ok_response("backup"))
        assert answer == "backup" and waits == 1
        assert models[0] == models[1] != models[2]


class TestHealthReflectsRealCalls:
    """Suggestion 4: /health must notice an outage instead of remembering the first success."""

    def _provider_with(self, side_effect) -> tuple:
        provider = HFServerlessProvider(config=_cfg(fallback_ids=[]))
        client = MagicMock()
        client.post = AsyncMock(side_effect=side_effect)
        return provider, client

    def test_failure_after_success_turns_unhealthy(self):
        provider, client = self._provider_with([_ok_response(), _status_error(402)])
        with patch.object(provider, "_ensure_client", new_callable=AsyncMock, return_value=client):
            _run(provider.complete("x"))
            assert _run(provider.health_check()) is True
            with pytest.raises(httpx.HTTPStatusError):
                _run(provider.complete("x"))
            assert _run(provider.health_check()) is False
        assert "402" in provider.get_status()["last_error"]
        assert client.post.call_count == 2  # health used the real calls, no probe

    def test_recovery_clears_the_failure(self):
        provider, client = self._provider_with([_status_error(503), _ok_response()])
        with patch.object(provider, "_ensure_client", new_callable=AsyncMock, return_value=client):
            with pytest.raises(httpx.HTTPStatusError):
                _run(provider.complete("x"))
            _run(provider.complete("x"))
            assert _run(provider.health_check()) is True
        assert provider.get_status()["last_error"] is None

    def test_probes_when_nothing_recent_and_caches_the_answer(self):
        provider, client = self._provider_with([_ok_response()])
        with patch.object(provider, "_ensure_client", new_callable=AsyncMock, return_value=client):
            assert _run(provider.health_check()) is True
            assert _run(provider.health_check()) is True
        assert client.post.call_count == 1

    def test_stale_success_is_rechecked(self):
        provider, client = self._provider_with([_ok_response(), _status_error(402)])
        with patch.object(provider, "_ensure_client", new_callable=AsyncMock, return_value=client):
            assert _run(provider.health_check()) is True
            provider._last_success_at -= 13 * 3600  # older than the 12-hour probe interval
            assert _run(provider.health_check()) is False
        assert client.post.call_count == 2

    def test_probes_at_most_once_per_interval_even_after_a_failure(self):
        """Fly's 30s check no longer probes; repeated /health calls within 12h reuse the answer."""
        provider, client = self._provider_with([_status_error(503), _ok_response()])
        with patch.object(provider, "_ensure_client", new_callable=AsyncMock, return_value=client):
            for _ in range(5):
                assert _run(provider.health_check()) is False
        assert client.post.call_count == 1

    def test_no_token_is_unhealthy_without_a_call(self):
        provider, client = self._provider_with([_ok_response()])
        provider._config = _cfg(token="")
        with patch.object(provider, "_ensure_client", new_callable=AsyncMock, return_value=client):
            assert _run(provider.health_check()) is False
        client.post.assert_not_called()
