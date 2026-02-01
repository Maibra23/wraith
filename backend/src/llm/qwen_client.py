"""Qwen/Ollama implementation of the LLM client interface."""

from __future__ import annotations

import asyncio
import json
import re
from typing import Any, AsyncIterator, Dict, Optional

import httpx

from .base import LLMBase, LLMConfig


class QwenClient(LLMBase):
    """LLM client for Ollama-hosted Qwen models."""

    def __init__(self, config: Optional[LLMConfig] = None) -> None:
        """
        Create a new Qwen/Ollama client.

        Args:
            config: Optional client configuration. Defaults are suitable for local Ollama.
        """
        self.config: LLMConfig = config or LLMConfig()
        self._client = httpx.AsyncClient(
            base_url=self.config.base_url,
            timeout=self.config.timeout,
            headers={"Content-Type": "application/json"},
        )

    async def complete(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> str:
        """
        Generate a completion for the given prompt using Ollama `/api/generate`.

        Retries on connection/timeout errors with exponential backoff.
        """
        payload: Dict[str, Any] = {
            "model": self.config.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }
        if system_prompt:
            payload["system"] = system_prompt

        last_exc: Optional[BaseException] = None
        for attempt in range(self.config.max_retries):
            try:
                resp = await self._client.post("/api/generate", json=payload)
                resp.raise_for_status()
                data = resp.json()
                text = data.get("response")
                if not isinstance(text, str):
                    raise RuntimeError(
                        "Ollama returned an unexpected response shape: missing 'response' text."
                    )
                return text
            except (httpx.ConnectError, httpx.TimeoutException) as exc:
                last_exc = exc
                if attempt == self.config.max_retries - 1:
                    break
                await asyncio.sleep(self.config.retry_delay * (2**attempt))
            except httpx.HTTPStatusError as exc:
                status = exc.response.status_code
                body = exc.response.text
                raise RuntimeError(
                    "LLM request failed with HTTP status "
                    f"{status}. Ensure Ollama is running at '{self.config.base_url}' "
                    f"and the model '{self.config.model}' is available. Response body: {body}"
                ) from exc
            except (json.JSONDecodeError, ValueError) as exc:
                raise RuntimeError(
                    "LLM request succeeded but response was not valid JSON. "
                    "This may indicate an incompatible Ollama proxy or unexpected server output."
                ) from exc

        raise RuntimeError(
            "Failed to connect to Ollama after "
            f"{self.config.max_retries} attempt(s). Ensure Ollama is running at "
            f"'{self.config.base_url}' and try `ollama pull {self.config.model}`. "
            f"Last error: {last_exc!r}"
        ) from last_exc

    async def complete_json(
        self,
        prompt: str,
        schema: Dict[str, Any],
        system_prompt: Optional[str] = None,
        temperature: float = 0.3,
    ) -> Dict[str, Any]:
        """
        Generate a JSON completion.

        The prompt is augmented with strict JSON-only instructions and the provided schema.
        """
        schema_text = json.dumps(schema, ensure_ascii=False)
        json_prompt = (
            f"{prompt}\n\n"
            "Return ONLY a single valid JSON object that matches this JSON schema. "
            "Do not include markdown, code fences, or any explanation.\n"
            f"SCHEMA:\n{schema_text}\n"
        )
        effective_temperature = min(temperature, 0.3)
        text = await self.complete(
            prompt=json_prompt,
            system_prompt=system_prompt,
            temperature=effective_temperature,
            max_tokens=2048,
        )
        return self._extract_json(text)

    async def stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[str]:
        """
        Stream completion text chunks from Ollama `/api/generate`.

        Yields:
            Text chunks as they arrive.
        """
        payload: Dict[str, Any] = {
            "model": self.config.model,
            "prompt": prompt,
            "stream": True,
            "options": {"temperature": temperature},
        }
        if system_prompt:
            payload["system"] = system_prompt

        try:
            async with self._client.stream("POST", "/api/generate", json=payload) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    chunk = data.get("response")
                    if isinstance(chunk, str) and chunk:
                        yield chunk
                    if data.get("done") is True:
                        break
        except (httpx.ConnectError, httpx.TimeoutException) as exc:
            raise RuntimeError(
                f"Failed to stream from Ollama at '{self.config.base_url}'. "
                f"Ensure it is running and accessible. Error: {exc!r}"
            ) from exc
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            body = exc.response.text
            raise RuntimeError(
                f"Streaming request failed with HTTP status {status}. "
                f"Response body: {body}"
            ) from exc

    async def health_check(self) -> bool:
        """
        Check if Ollama is reachable and the configured model is available.

        Returns:
            True if Ollama responds and the model appears in `/api/tags`, else False.
        """
        try:
            resp = await self._client.get("/api/tags")
            resp.raise_for_status()
            data = resp.json()
            models = data.get("models", [])
            if not isinstance(models, list):
                return False

            wanted = self.config.model
            wanted_base = wanted.split(":")[0]
            for m in models:
                if not isinstance(m, dict):
                    continue
                name = m.get("name")
                if not isinstance(name, str):
                    continue
                if name == wanted or name.startswith(wanted_base):
                    return True
            return False
        except Exception:
            return False

    async def close(self) -> None:
        """
        Close the underlying HTTP client.

        Call this during application shutdown to avoid resource leaks.
        """
        await self._client.aclose()

    def _extract_json(self, text: str) -> Dict[str, Any]:
        """
        Extract a JSON object from a model response.

        Extraction strategy:
        1) Direct `json.loads(text)`
        2) Extract from ```json ... ``` code fences
        3) Extract first balanced `{...}` block (brace matching)
        """
        # Try 1: direct parse
        try:
            parsed = json.loads(text)
            if isinstance(parsed, dict):
                return parsed
            raise json.JSONDecodeError("Expected a JSON object", text, 0)
        except json.JSONDecodeError:
            pass

        # Try 2: fenced code block
        fence_match = re.search(r"```json\s*(.*?)\s*```", text, flags=re.DOTALL | re.IGNORECASE)
        if fence_match:
            candidate = fence_match.group(1).strip()
            try:
                parsed = json.loads(candidate)
                if isinstance(parsed, dict):
                    return parsed
                raise json.JSONDecodeError("Expected a JSON object", candidate, 0)
            except json.JSONDecodeError:
                pass

        # Try 3: first balanced object with basic string handling
        start = text.find("{")
        if start >= 0:
            depth = 0
            in_string = False
            escape = False
            for i in range(start, len(text)):
                ch = text[i]
                if in_string:
                    if escape:
                        escape = False
                    elif ch == "\\":
                        escape = True
                    elif ch == '"':
                        in_string = False
                    continue

                if ch == '"':
                    in_string = True
                    continue
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        candidate = text[start : i + 1]
                        try:
                            parsed = json.loads(candidate)
                            if isinstance(parsed, dict):
                                return parsed
                            raise json.JSONDecodeError("Expected a JSON object", candidate, 0)
                        except json.JSONDecodeError:
                            break

        raise json.JSONDecodeError("Could not extract JSON", text, 0)
