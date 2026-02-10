"""Unit tests for LocalLLMProvider with mocked llama-cpp-python."""

import asyncio
import json
from unittest.mock import MagicMock, patch

import pytest

from backend.src.llm.local_provider import LocalLLMProvider
from backend.src.llm.config import LocalLLMConfig


@pytest.fixture
def config(tmp_path):
    """Create a config pointing at a temp directory with a fake model file."""
    model_file = tmp_path / "test-model.gguf"
    model_file.write_bytes(b"fake")
    return LocalLLMConfig(
        model_dir=tmp_path,
        primary_model="test-model.gguf",
        fallback_model="test-model.gguf",
        n_gpu_layers=0,
        load_timeout_seconds=10,
        inference_timeout_seconds=10,
    )


@pytest.fixture
def provider(config):
    return LocalLLMProvider(config=config)


def _mock_chat_response(content: str):
    return {"choices": [{"message": {"content": content}}]}


class TestExtractJson:
    def test_direct_json(self, provider):
        text = '{"a": 1, "b": 2}'
        assert provider._extract_json(text) == {"a": 1, "b": 2}

    def test_json_from_markdown(self, provider):
        text = 'Some text\n```json\n{"x": 42}\n```\nmore'
        assert provider._extract_json(text) == {"x": 42}

    def test_json_from_text(self, provider):
        text = 'Answer: {"key": "value"} done'
        assert provider._extract_json(text) == {"key": "value"}

    def test_raises_on_invalid(self, provider):
        with pytest.raises(json.JSONDecodeError):
            provider._extract_json("no json here at all")

    def test_strips_qwen3_think_tags(self, provider):
        text = '<think>reasoning here</think>\n{"result": true}'
        assert provider._extract_json(text) == {"result": True}

    def test_strips_unclosed_think_tags(self, provider):
        text = '<think>partial reasoning\n{"result": 42}'
        assert provider._extract_json(text) == {"result": 42}


class TestInitialize:
    def test_initialize_loads_primary(self, provider, config):
        mock_llama = MagicMock()
        with patch("backend.src.llm.local_provider.Llama", return_value=mock_llama):
            result = asyncio.run(provider.initialize())
        assert result is True
        assert provider.is_loaded
        assert provider.active_model == config.primary_model

    def test_initialize_falls_back_on_primary_failure(self, provider, config):
        call_count = 0

        def side_effect(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise RuntimeError("GPU init failed")
            return MagicMock()

        with patch("backend.src.llm.local_provider.Llama", side_effect=side_effect):
            result = asyncio.run(provider.initialize())
        assert result is True
        assert provider.is_loaded

    def test_initialize_returns_false_when_all_fail(self, provider):
        with patch("backend.src.llm.local_provider.Llama", side_effect=RuntimeError("fail")):
            result = asyncio.run(provider.initialize())
        assert result is False
        assert not provider.is_loaded


class TestComplete:
    def test_complete_returns_response(self, provider):
        mock_model = MagicMock()
        mock_model.create_chat_completion.return_value = _mock_chat_response("Hello world")
        provider._model = mock_model
        provider._is_loaded = True

        result = asyncio.run(provider.complete("Say hello"))
        assert result == "Hello world"
        mock_model.create_chat_completion.assert_called_once()

    def test_complete_auto_initializes(self, provider):
        mock_model = MagicMock()
        mock_model.create_chat_completion.return_value = _mock_chat_response("Ok")
        with patch("backend.src.llm.local_provider.Llama", return_value=mock_model):
            result = asyncio.run(provider.complete("Hi"))
        assert result == "Ok"


class TestHealthCheck:
    def test_health_check_success(self, provider):
        mock_model = MagicMock()
        mock_model.create_chat_completion.return_value = _mock_chat_response("ok")
        provider._model = mock_model
        provider._is_loaded = True

        assert asyncio.run(provider.health_check()) is True

    def test_health_check_failure_on_error(self, provider):
        mock_model = MagicMock()
        mock_model.create_chat_completion.side_effect = RuntimeError("broken")
        provider._model = mock_model
        provider._is_loaded = True

        assert asyncio.run(provider.health_check()) is False


class TestGpuUsageCap:
    def test_safe_gpu_layers_returns_zero_when_over_cap(self, provider):
        provider.config.n_gpu_layers = -1
        provider.config.max_gpu_usage = 0.90
        with patch.object(provider, "_get_gpu_usage", return_value=0.92):
            assert provider._safe_gpu_layers() == 0

    def test_safe_gpu_layers_returns_zero_when_exactly_at_cap(self, provider):
        provider.config.n_gpu_layers = -1
        provider.config.max_gpu_usage = 0.90
        with patch.object(provider, "_get_gpu_usage", return_value=0.90):
            assert provider._safe_gpu_layers() == 0

    def test_safe_gpu_layers_returns_configured_when_under_cap(self, provider):
        provider.config.n_gpu_layers = -1
        provider.config.max_gpu_usage = 0.90
        with patch.object(provider, "_get_gpu_usage", return_value=0.50):
            assert provider._safe_gpu_layers() == -1

    def test_safe_gpu_layers_returns_configured_when_no_gpu_info(self, provider):
        provider.config.n_gpu_layers = -1
        with patch.object(provider, "_get_gpu_usage", return_value=None):
            assert provider._safe_gpu_layers() == -1

    def test_load_model_uses_cpu_only_when_vram_cap_triggered(self, provider, config):
        """When _safe_gpu_layers returns 0 (VRAM at 90%+), _load_model skips GPU and loads CPU-only."""
        provider.config.n_gpu_layers = -1
        provider.config.max_gpu_usage = 0.90
        try_load_calls = []

        async def capture_try_load(path, n_gpu_layers):
            try_load_calls.append((path, n_gpu_layers))
            provider._model = MagicMock()
            provider._active_model_path = path
            return True

        with patch.object(provider, "_get_gpu_usage", return_value=0.95):
            with patch.object(provider, "_try_load", side_effect=capture_try_load):
                result = asyncio.run(provider._load_model(config.primary_model_path))
        assert result is True
        assert len(try_load_calls) == 1
        assert try_load_calls[0][1] == 0, "Should load with n_gpu_layers=0 (CPU-only) when VRAM cap triggered"
