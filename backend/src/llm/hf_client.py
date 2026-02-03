"""HuggingFace client using Router API (OpenAI-compatible chat completions)."""

from __future__ import annotations

import asyncio
import json
import os
import re
from typing import Any, AsyncIterator, Dict, List, Optional

import httpx

from .base import LLMBase, LLMConfig


HF_ROUTER_BASE = "https://router.huggingface.co/v1"
DEFAULT_MODEL_ID = "Qwen/Qwen2.5-72B-Instruct"
DEFAULT_MODEL_FALLBACK = "deepseek-ai/DeepSeek-R1"
HF_TOKEN_HELP = (
    "Your token needs 'Inference Providers' permission. "
    "Create a fine-grained token at: "
    "https://huggingface.co/settings/tokens/new?ownUserPermissions=inference.serverless.write&tokenType=fineGrained"
)


def _is_model_not_supported(body: str) -> bool:
    try:
        data = json.loads(body)
        err = data.get("error") if isinstance(data, dict) else None
        if isinstance(err, dict) and err.get("code") == "model_not_supported":
            return True
        if isinstance(err, str) and "not supported" in err.lower():
            return True
    except Exception:
        pass
    return False


class HuggingFaceClient(LLMBase):
    """LLM client using HuggingFace Router API (OpenAI-compatible)."""

    def __init__(self, config: Optional[LLMConfig] = None) -> None:
        token = os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_TOKEN")
        if not token:
            raise ValueError(
                "HF_TOKEN not set. Set it or run: pip install huggingface_hub && huggingface_hub login"
            )
        model_id = os.getenv("HF_MODEL_ID", DEFAULT_MODEL_ID)
        fallback_id = os.getenv("HF_MODEL_FALLBACK", DEFAULT_MODEL_FALLBACK)
        self._model_ids: List[str] = [model_id, fallback_id]
        self._current_model_idx: int = 0
        self.config: LLMConfig = config or LLMConfig(
            base_url=HF_ROUTER_BASE,
            model=model_id,
            timeout=60.0,
            max_retries=3,
            retry_delay=1.0,
        )
        self._client = httpx.AsyncClient(
            base_url=self.config.base_url,
            timeout=self.config.timeout,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
        )

    def _current_model(self) -> str:
        return self._model_ids[self._current_model_idx]

    def _messages(
        self, prompt: str, system_prompt: Optional[str] = None
    ) -> List[Dict[str, str]]:
        msgs: List[Dict[str, str]] = []
        if system_prompt:
            msgs.append({"role": "system", "content": system_prompt})
        msgs.append({"role": "user", "content": prompt})
        return msgs

    async def complete(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> str:
        msgs = self._messages(prompt, system_prompt)
        last_exc: Optional[BaseException] = None
        for model_idx in range(len(self._model_ids)):
            self._current_model_idx = model_idx
            model = self._current_model()
            payload: Dict[str, Any] = {
                "model": model,
                "messages": msgs,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "stream": False,
            }
            for attempt in range(self.config.max_retries):
                try:
                    resp = await self._client.post("/chat/completions", json=payload)
                    if resp.status_code == 403:
                        raise RuntimeError(HF_TOKEN_HELP)
                    if resp.status_code == 400 and _is_model_not_supported(resp.text):
                        break
                    resp.raise_for_status()
                    data = resp.json()
                    choices = data.get("choices")
                    if not choices or not isinstance(choices, list):
                        raise RuntimeError(f"Unexpected response: {data}")
                    msg = choices[0].get("message")
                    if not msg or not isinstance(msg, dict):
                        raise RuntimeError(f"Unexpected message: {choices[0]}")
                    content = msg.get("content")
                    if content is None:
                        content = ""
                    return str(content).strip()
                except (httpx.ConnectError, httpx.TimeoutException) as exc:
                    last_exc = exc
                    if attempt == self.config.max_retries - 1:
                        break
                    await asyncio.sleep(self.config.retry_delay * (2**attempt))
                except httpx.HTTPStatusError as exc:
                    status = exc.response.status_code
                    body = exc.response.text
                    if status == 429:
                        raise RuntimeError("HF rate limit exceeded.") from exc
                    if status == 401:
                        raise RuntimeError(
                            "HF auth failed. Check HF_TOKEN or run: huggingface_hub login"
                        ) from exc
                    if status == 400 and _is_model_not_supported(body):
                        last_exc = RuntimeError(f"Model {model} not supported: {body}")
                        break
                    raise RuntimeError(f"HF request failed {status}: {body}") from exc
        raise RuntimeError(
            f"HF connection failed: neither primary nor fallback model succeeded. "
            f"Last error: {last_exc!r}"
        ) from last_exc

    async def complete_json(
        self,
        prompt: str,
        schema: Dict[str, Any],
        system_prompt: Optional[str] = None,
        temperature: float = 0.3,
    ) -> Dict[str, Any]:
        schema_text = json.dumps(schema, ensure_ascii=False, indent=2)
        json_instruction = (
            "Return ONLY a valid JSON object matching this schema. "
            "No markdown, code fences, or explanation.\n"
            f"SCHEMA:\n{schema_text}"
        )
        full_prompt = f"{prompt}\n\n{json_instruction}"
        eff_temp = min(temperature, 0.3)
        text = await self.complete(
            prompt=full_prompt,
            system_prompt=system_prompt,
            temperature=eff_temp,
            max_tokens=2048,
        )
        return self._extract_json(text)

    async def stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[str]:
        msgs = self._messages(prompt, system_prompt)
        for model_idx in range(len(self._model_ids)):
            self._current_model_idx = model_idx
            model = self._current_model()
            payload: Dict[str, Any] = {
                "model": model,
                "messages": msgs,
                "max_tokens": 2048,
                "temperature": temperature,
                "stream": True,
            }
            try:
                async with self._client.stream(
                    "POST", "/chat/completions", json=payload
                ) as resp:
                    if resp.status_code == 403:
                        raise RuntimeError(HF_TOKEN_HELP)
                    if resp.status_code == 400:
                        body = await resp.aread()
                        if _is_model_not_supported(body.decode("utf-8", "replace")):
                            continue
                    resp.raise_for_status()
                    async for line in resp.aiter_lines():
                        if not line or not line.startswith("data: "):
                            continue
                        data = line[6:].strip()
                        if data == "[DONE]":
                            break
                        try:
                            obj = json.loads(data)
                        except json.JSONDecodeError:
                            continue
                        for c in obj.get("choices") or []:
                            delta = c.get("delta") or {}
                            part = delta.get("content")
                            if isinstance(part, str) and part:
                                yield part
                    return
            except (httpx.ConnectError, httpx.TimeoutException) as exc:
                raise RuntimeError(f"HF stream failed: {exc!r}") from exc
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code == 400 and _is_model_not_supported(
                    exc.response.text
                ):
                    continue
                raise RuntimeError(
                    f"HF stream HTTP {exc.response.status_code}: {exc.response.text}"
                ) from exc
        raise RuntimeError(
            "HF stream failed: neither primary nor fallback model succeeded."
        )

    async def health_check(self) -> bool:
        for model_idx in range(len(self._model_ids)):
            self._current_model_idx = model_idx
            model = self._current_model()
            try:
                r = await self._client.post(
                    "/chat/completions",
                    json={
                        "model": model,
                        "messages": [{"role": "user", "content": "Hi"}],
                        "max_tokens": 1,
                        "stream": False,
                    },
                )
                if r.status_code == 403:
                    return False
                if r.status_code == 200:
                    return True
                if r.status_code == 400 and _is_model_not_supported(r.text):
                    continue
            except Exception:
                pass
        return False

    async def close(self) -> None:
        await self._client.aclose()

    def _extract_json(self, text: str) -> Dict[str, Any]:
        text = text.strip()
        try:
            parsed = json.loads(text)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass
        m = re.search(r"```(?:json)?\s*(\{[\s\S]*?\})\s*```", text, re.IGNORECASE)
        if m:
            try:
                parsed = json.loads(m.group(1))
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                pass
        start = text.find("{")
        if start >= 0:
            depth = 0
            for i in range(start, len(text)):
                if text[i] == "{":
                    depth += 1
                elif text[i] == "}":
                    depth -= 1
                    if depth == 0:
                        try:
                            parsed = json.loads(text[start : i + 1])
                            if isinstance(parsed, dict):
                                return parsed
                        except json.JSONDecodeError:
                            break
        raise json.JSONDecodeError("No JSON object found", text, 0)
