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
    for key in ("HF_TOKEN_FALLBACK", "HUGGINGFACE_TOKEN_FALLBACK", "hf_token_fallback"):
        monkeypatch.delenv(key, raising=False)
    cfg = HFConfig.from_env()
    assert cfg.token == "hf_abc"
    assert cfg.token_fallback == ""
    assert cfg.model_id == "Qwen/Qwen3-14B:nscale"
    assert "Qwen/Qwen3-32B:ovhcloud" in cfg.fallback_ids
    assert cfg.model_chain()[0] == "Qwen/Qwen3-14B:nscale"


def test_hf_config_fallback_token_from_env(monkeypatch):
    monkeypatch.setenv("HF_TOKEN", "hf_primary")
    monkeypatch.setenv("HF_TOKEN_FALLBACK", "hf_fallback")
    cfg = HFConfig.from_env()
    assert cfg.token == "hf_primary"
    assert cfg.token_fallback == "hf_fallback"


def test_hf_provider_complete_mocked():
    async def _test():
        config = HFConfig(
            token="hf_test",
            token_fallback="",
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
            token_fallback="",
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
            token_fallback="",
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
            token_fallback="",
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
        config = HFConfig(token="hf_test", token_fallback="", model_id=chain[0], fallback_ids=chain[1:],
                          model_suffix="", base_url="https://router.huggingface.co",
                          timeout_seconds=30.0, max_retries=2)
        provider = HFServerlessProvider(config=config)
        payloads = []

        def _post(url, json):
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
