"""Unit tests for LLM clients (HuggingFace and Qwen) with mocked HTTP."""

import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from llm import HuggingFaceClient, QwenClient


@pytest.fixture
def hf_client():
    with patch.dict("os.environ", {"HF_TOKEN": "hf_test"}):
        return HuggingFaceClient()


@pytest.fixture
def qwen_client():
    return QwenClient()


def test_hf_complete_returns_response(hf_client):
    hf_client._client = AsyncMock()
    hf_client._client.post = AsyncMock(
        return_value=MagicMock(
            status_code=200,
            json=lambda: {
                "choices": [{"message": {"content": "Two G's."}}],
            },
            text="",
        )
    )
    out = asyncio.run(hf_client.complete("How many G's in huggingface?", max_tokens=10))
    assert out == "Two G's."
    hf_client._client.post.assert_called_once()


def test_hf_complete_falls_back_on_model_not_supported(hf_client):
    hf_client._client = AsyncMock()
    first = MagicMock(status_code=400, text='{"error":{"code":"model_not_supported"}}')
    second = MagicMock(
        status_code=200,
        json=lambda: {"choices": [{"message": {"content": "Ok"}}]},
        text="",
    )
    hf_client._client.post = AsyncMock(side_effect=[first, second])
    out = asyncio.run(hf_client.complete("Hi", max_tokens=5))
    assert out == "Ok"
    assert hf_client._client.post.call_count == 2


def test_hf_complete_raises_on_auth_failure(hf_client):
    import httpx
    resp = MagicMock(status_code=401, text="Unauthorized")
    resp.raise_for_status = MagicMock(
        side_effect=httpx.HTTPStatusError("401", request=MagicMock(), response=resp)
    )
    hf_client._client = AsyncMock()
    hf_client._client.post = AsyncMock(return_value=resp)
    with pytest.raises(RuntimeError, match="auth failed|HF_TOKEN"):
        asyncio.run(hf_client.complete("Hi", max_tokens=5))


def test_qwen_complete_returns_response(qwen_client):
    qwen_client._client = AsyncMock()
    qwen_client._client.post = AsyncMock(
        return_value=MagicMock(
            status_code=200,
            json=lambda: {"response": "Game theory is..."},
        )
    )
    out = asyncio.run(qwen_client.complete("What is game theory?", max_tokens=20))
    assert "Game theory" in out
    qwen_client._client.post.assert_called_once()


def test_extract_json_direct(qwen_client):
    text = '{"a": 1, "b": 2}'
    assert qwen_client._extract_json(text) == {"a": 1, "b": 2}


def test_extract_json_from_markdown(qwen_client):
    text = 'Some text\n```json\n{"x": 42}\n```\nmore'
    assert qwen_client._extract_json(text) == {"x": 42}


def test_extract_json_from_text(qwen_client):
    text = 'Answer: {"key": "value"} done'
    assert qwen_client._extract_json(text) == {"key": "value"}


def test_extract_json_raises_on_invalid(qwen_client):
    with pytest.raises(json.JSONDecodeError):
        qwen_client._extract_json("no json here at all")


def test_health_check_success(qwen_client):
    qwen_client._client = AsyncMock()
    qwen_client._client.get = AsyncMock(
        return_value=MagicMock(
            status_code=200,
            json=lambda: {"models": [{"name": "qwen2.5:8b"}]},
        )
    )
    assert asyncio.run(qwen_client.health_check()) is True


def test_health_check_failure(qwen_client):
    qwen_client._client = AsyncMock()
    qwen_client._client.get = AsyncMock(side_effect=Exception("connection refused"))
    assert asyncio.run(qwen_client.health_check()) is False
