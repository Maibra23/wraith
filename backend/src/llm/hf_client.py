"""HuggingFace client using huggingface_hub InferenceClient (Inference Providers / serverless)."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
from typing import Any, AsyncIterator, Dict, List, Optional

from .base import LLMBase, LLMConfig
from .model_registry import get_model_chain, get_primary_model, get_model_config

logger = logging.getLogger(__name__)

HF_TOKEN_HELP = (
    "Your token needs 'Make calls to the serverless Inference API' permission. "
    "Create a fine-grained token at: "
    "https://huggingface.co/settings/tokens/new?ownUserPermissions=inference.serverless.write&tokenType=fineGrained"
)


class HuggingFaceClient(LLMBase):
    """LLM client using huggingface_hub InferenceClient (Inference Providers)."""

    def __init__(self, config: Optional[LLMConfig] = None) -> None:
        token = os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_TOKEN")
        if not token:
            raise ValueError(
                "HF_TOKEN not set. Set it or run: pip install huggingface_hub && huggingface_hub login"
            )
        
        # Use model registry for chain
        self._model_ids: List[str] = get_model_chain()
        self._current_model_idx: int = 0
        primary_model = get_primary_model()
        
        logger.info(f"Initializing HuggingFaceClient with model chain: {self._model_ids}")
        
        self.config: LLMConfig = config or LLMConfig(
            base_url="",  # Not used with InferenceClient
            model=primary_model,
            timeout=float(os.getenv("LLM_TIMEOUT", "60")),
            max_retries=int(os.getenv("LLM_MAX_RETRIES", "3")),
            retry_delay=1.0,
        )
        self._token = token
        from huggingface_hub import InferenceClient

        self._client = InferenceClient(
            model=primary_model,
            token=token,
            timeout=self.config.timeout,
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

    def _complete_sync(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> str:
        msgs = self._messages(prompt, system_prompt)
        model = self._current_model()
        try:
            output = self._client.chat_completion(
                messages=msgs,
                model=model,
                stream=False,
                max_tokens=max_tokens,
                temperature=temperature,
            )
        except Exception as exc:
            msg = str(exc).lower()
            if "401" in msg or "unauthorized" in msg or "auth" in msg:
                raise RuntimeError(
                    "HF auth failed. Check HF_TOKEN or run: huggingface_hub login"
                ) from exc
            if "403" in msg or "forbidden" in msg or "inference" in msg:
                raise RuntimeError(HF_TOKEN_HELP) from exc
            if "429" in msg or "rate" in msg:
                raise RuntimeError("HF rate limit exceeded.") from exc
            raise
        choices = getattr(output, "choices", None) or []
        if not choices:
            raise RuntimeError(f"Unexpected response: {output}")
        msg = getattr(choices[0], "message", None) or choices[0]
        content = getattr(msg, "content", None) or (msg if isinstance(msg, dict) else {}).get("content")
        if content is None:
            content = ""
        return str(content).strip()

    async def complete(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> str:
        last_exc: Optional[BaseException] = None
        for model_idx in range(len(self._model_ids)):
            self._current_model_idx = model_idx
            for attempt in range(self.config.max_retries):
                try:
                    return await asyncio.to_thread(
                        self._complete_sync,
                        prompt=prompt,
                        system_prompt=system_prompt,
                        temperature=temperature,
                        max_tokens=max_tokens,
                    )
                except (RuntimeError, OSError, ConnectionError) as exc:
                    last_exc = exc
                    if "auth" in str(exc).lower() or "HF_TOKEN" in str(exc):
                        raise
                    if attempt < self.config.max_retries - 1:
                        await asyncio.sleep(self.config.retry_delay * (2**attempt))
                    else:
                        break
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
        model = self._current_model()
        queue: asyncio.Queue[Optional[str]] = asyncio.Queue()

        def _stream_worker():
            try:
                for chunk in self._client.chat_completion(
                    messages=msgs,
                    model=model,
                    stream=True,
                    max_tokens=2048,
                    temperature=temperature,
                ):
                    delta = getattr(chunk, "choices", [None])[0]
                    if delta:
                        d = getattr(delta, "delta", None) or (
                            delta if isinstance(delta, dict) else {}
                        )
                        content = getattr(d, "content", None) or (
                            d.get("content") if isinstance(d, dict) else None
                        )
                        if isinstance(content, str) and content:
                            queue.put_nowait(content)
            except Exception as e:
                queue.put_nowait(f"__STREAM_ERROR__{type(e).__name__}: {e}")
            finally:
                queue.put_nowait(None)

        loop = asyncio.get_event_loop()
        loop.run_in_executor(None, _stream_worker)
        while True:
            chunk = await queue.get()
            if chunk is None:
                break
            if chunk.startswith("__STREAM_ERROR__"):
                raise RuntimeError(
                    "HF stream failed: " + chunk.replace("__STREAM_ERROR__", "")
                ) from None
            yield chunk

    async def health_check(self) -> bool:
        for model_idx in range(len(self._model_ids)):
            self._current_model_idx = model_idx
            model = self._current_model()
            try:
                output = await asyncio.to_thread(
                    self._client.chat_completion,
                    messages=[{"role": "user", "content": "Hi"}],
                    model=model,
                    stream=False,
                    max_tokens=1,
                )
                if output and getattr(output, "choices", None):
                    return True
            except Exception:
                pass
        return False

    async def close(self) -> None:
        pass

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
