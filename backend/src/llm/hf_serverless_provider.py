"""HuggingFace serverless LLM provider (OpenAI-compatible router API)."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from typing import Any, AsyncIterator, Dict, List, Optional

import httpx

from .base import LLMBase
from .budget import daily_budget
from .exceptions import LLMError
from .hf_config import HFConfig

logger = logging.getLogger(__name__)

HF_ROUTER_CHAT_URL = "/v1/chat/completions"

# "Too many requests" usually passes within seconds. One more try with the main model is quicker
# than the slower backup, which also reads scenarios less well.
BUSY_RETRY_SECONDS = 2.0

# /health reports the outcome of the latest AI call (a real analysis or a probe) and sends its
# own 5-token probe only when there has been no call for this long: at most 2 probes a day.
# Fly's 30s machine check uses /health/live, which never calls the AI.
HEALTH_PROBE_INTERVAL_SECONDS = 12 * 3600.0
# Below Fly's 10s check timeout, so /health always answers.
HEALTH_PROBE_TIMEOUT_SECONDS = 8.0


# Qwen 3.5 and later think by default and ignore the "/no_think" text switch that Qwen3
# honors; thinking must be turned off through the chat template instead, or every call
# pays (in time and tokens) for a hidden reasoning trace.
_THINK_BY_DEFAULT = re.compile(r"qwen/qwen3\.[5-9]", re.IGNORECASE)


def _thinking_controls(model_id: str) -> Dict[str, Any]:
    """Extra request fields that switch off default thinking for models that need it."""
    if _THINK_BY_DEFAULT.search(model_id or ""):
        return {"chat_template_kwargs": {"enable_thinking": False}}
    return {}


def _strip_think_tags(text: str) -> str:
    """Remove Qwen3 <think>...</think> reasoning traces from output."""
    if not text:
        return text
    cleaned = re.sub(r"<think>[\s\S]*?</think>\s*", "", text).strip()
    if cleaned.startswith("<think>"):
        for marker in ("\n## ", "\n# ", "\n**"):
            idx = cleaned.find(marker)
            if idx >= 0:
                cleaned = cleaned[idx:].strip()
                break
        else:
            cleaned = re.sub(r"^<think>[^<]*", "", cleaned).strip()
    return cleaned


_ARITH_VALUE = re.compile(r"(:\s*)(-?\(?\s*-?\d[\d.\s+\-*/()]*\d\s*\)?)(?=\s*[,}\]\n])")


def _safe_arithmetic(expr: str) -> Optional[float]:
    """Evaluate an expression of numbers and + - * / ( ) only; anything else returns None."""
    import ast
    import operator

    ops = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}

    def ev(node: ast.AST) -> float:
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return float(node.value)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            v = ev(node.operand)
            return -v if isinstance(node.op, ast.USub) else v
        if isinstance(node, ast.BinOp) and type(node.op) in ops:
            return ops[type(node.op)](ev(node.left), ev(node.right))
        raise ValueError("not plain arithmetic")

    try:
        return ev(ast.parse(expr.strip(), mode="eval").body)
    except (SyntaxError, ValueError, ZeroDivisionError):
        return None


def _evaluate_value_arithmetic(text: str) -> str:
    """
    Models sometimes show their working inside JSON ("value": 30000 + 10000 - 5000 * 2),
    which is not valid JSON. Replace such unquoted arithmetic values with their result.
    """
    def repl(m: "re.Match[str]") -> str:
        expr = m.group(2)
        if not re.search(r"\d\s*[-+*/]\s*\(?\s*-?\d", expr):
            return m.group(0)  # a plain number, leave as is
        value = _safe_arithmetic(expr)
        if value is None:
            return m.group(0)
        return m.group(1) + (str(int(value)) if value == int(value) else repr(value))

    return _ARITH_VALUE.sub(repl, text)


def _extract_json(text: str) -> Dict[str, Any]:
    """Extract JSON from model output, handling thinking tags and markdown."""
    if not text:
        raise json.JSONDecodeError("Empty response", "", 0)
    original_text = text
    text = text.strip()
    think_pattern = r"<think>[\s\S]*?</think>\s*"
    text = re.sub(think_pattern, "", text).strip()
    if text.startswith("<think>"):
        think_end = text.find("</think>")
        json_start = text.find("{")
        if think_end >= 0:
            text = text[think_end + 8 :].strip()
        elif json_start >= 0:
            text = text[json_start:]
        else:
            raise json.JSONDecodeError(
                "Response contains only unclosed <think> tag",
                original_text[:200],
                0,
            )
    if text.startswith('"') and text.endswith('"'):
        text = text[1:-1]
    for prefix in ["Here is", "JSON:", "Output:", "Response:", "Result:"]:
        if text.lower().startswith(prefix.lower()):
            text = text[len(prefix) :].strip()
            if text.startswith(":"):
                text = text[1:].strip()
    if not text.strip():
        raise json.JSONDecodeError(
            "Empty or non-JSON response after stripping",
            (original_text[:200] if original_text else ""),
            0,
        )
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    arithmetic_fixed = _evaluate_value_arithmetic(text)
    if arithmetic_fixed != text:
        text = arithmetic_fixed
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
    for pattern in [r"```json\s*([\s\S]*?)\s*```", r"```\s*([\s\S]*?)\s*```"]:
        match = re.search(pattern, text)
        if match:
            try:
                return json.loads(match.group(1).strip())
            except json.JSONDecodeError:
                continue
    start = text.find("{")
    if start >= 0:
        depth = 0
        in_string = False
        escape_next = False
        for i in range(start, len(text)):
            char = text[i]
            if escape_next:
                escape_next = False
                continue
            if char == "\\":
                escape_next = True
                continue
            if char == '"' and not escape_next:
                in_string = not in_string
                continue
            if not in_string:
                if char == "{":
                    depth += 1
                elif char == "}":
                    depth -= 1
                    if depth == 0:
                        candidate = text[start : i + 1]
                        try:
                            return json.loads(candidate)
                        except json.JSONDecodeError:
                            fixed = re.sub(r",\s*}", "}", candidate)
                            fixed = re.sub(r",\s*]", "]", fixed)
                            try:
                                return json.loads(fixed)
                            except json.JSONDecodeError:
                                break
    raise json.JSONDecodeError(
        f"No valid JSON found in {len(original_text)} chars",
        original_text[:200],
        0,
    )


def _age(timestamp: Optional[float]) -> Optional[int]:
    return None if timestamp is None else int(time.monotonic() - timestamp)


class HFServerlessProvider(LLMBase):
    """LLM provider using HuggingFace serverless (router) API with model fallback chain."""

    def __init__(self, config: Optional[HFConfig] = None) -> None:
        self._config = config or HFConfig.from_env()
        self._client: Optional[httpx.AsyncClient] = None
        self._model_chain: List[str] = self._config.model_chain()
        self._current_model_index: int = 0
        self._active_model_name: str = self._model_chain[0] if self._model_chain else "none"
        self._is_loaded = False
        self._health_checked_once = False
        self._cloud_request_count: int = 0  # total requests sent to HF router (for debugging/billing)
        # Outcome of the latest call (monotonic seconds), so /health reflects real traffic
        self._last_success_at: Optional[float] = None
        self._last_failure_at: Optional[float] = None
        self._last_error: Optional[str] = None
        self._last_call_ok: Optional[bool] = None  # timestamps can tie on Windows; this can't
        self._probe_lock = asyncio.Lock()

    def _current_model_id(self) -> str:
        if 0 <= self._current_model_index < len(self._model_chain):
            return self._model_chain[self._current_model_index]
        return self._model_chain[0] if self._model_chain else ""

    def _full_model_id(self) -> str:
        return self._config.full_model_id(self._current_model_id())

    def _auth_token(self) -> str:
        return self._config.token

    async def _ensure_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self._config.base_url,
                timeout=self._config.timeout_seconds,
                headers={
                    "Authorization": f"Bearer {self._auth_token()}",
                    "Content-Type": "application/json",
                },
            )
        return self._client

    async def _request(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2048,
        _retry_401: bool = False,
    ) -> str:
        """Call chat completions; on failure try next model in chain. On 401, invalidate singleton and retry once."""
        try:
            content = await self._request_chain(messages, temperature, max_tokens, _retry_401)
        except Exception as e:
            self._record_outcome(error=e)
            raise
        self._record_outcome()
        return content

    def _record_outcome(self, error: Optional[BaseException] = None) -> None:
        now = time.monotonic()
        self._last_call_ok = error is None
        if error is None:
            self._last_success_at = now
            self._last_error = None
        else:
            self._last_failure_at = now
            self._last_error = f"{type(error).__name__}: {error}"[:300]

    async def _post_chat(
        self, client: httpx.AsyncClient, payload: Dict[str, Any], time_left: float
    ) -> httpx.Response:
        """Send one chat request and count it."""
        daily_budget.spend()
        self._cloud_request_count += 1
        return await client.post(
            HF_ROUTER_CHAT_URL, json=payload, timeout=min(self._config.timeout_seconds, time_left)
        )

    async def _request_chain(
        self,
        messages: List[Dict[str, str]],
        temperature: float,
        max_tokens: int,
        _retry_401: bool,
    ) -> str:
        last_error: Optional[Exception] = None
        deadline = time.monotonic() + self._config.total_timeout_seconds
        for idx in range(len(self._model_chain)):
            remaining = deadline - time.monotonic()
            if remaining < 1.0:
                logger.warning(
                    "HF call stopped after %.0fs without an answer; %d model(s) not tried",
                    self._config.total_timeout_seconds,
                    len(self._model_chain) - idx,
                )
                last_error = httpx.TimeoutException(
                    f"no answer within {self._config.total_timeout_seconds:.0f}s"
                )
                break
            self._current_model_index = idx
            self._active_model_name = self._current_model_id()
            client = await self._ensure_client()
            payload = {
                "model": self._full_model_id(),
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "stream": False,
                **_thinking_controls(self._current_model_id()),
            }
            try:
                resp = await self._post_chat(client, payload, remaining)
                if idx == 0 and resp.status_code == 429:
                    logger.info("HF model %s is busy; trying it once more", self._active_model_name)
                    await asyncio.sleep(BUSY_RETRY_SECONDS)
                    resp = await self._post_chat(client, payload, max(1.0, deadline - time.monotonic()))
                resp.raise_for_status()
                data = resp.json()
                choice = data.get("choices", [{}])[0]
                msg = choice.get("message", {})
                content = msg.get("content", "") or ""
                self._is_loaded = True
                return _strip_think_tags(content).strip()
            except (httpx.HTTPStatusError, httpx.RequestError, KeyError) as e:
                last_error = e
                if isinstance(e, httpx.HTTPStatusError) and e.response.status_code == 401:
                    break
                logger.warning(
                    "HF model %s failed: %r; trying next in chain",
                    self._active_model_name,
                    e,
                )
                continue
        if (
            last_error
            and not _retry_401
            and isinstance(last_error, httpx.HTTPStatusError)
            and last_error.response.status_code == 401
        ):
            if self._client is not None:
                await self._client.aclose()
                self._client = None
            from pathlib import Path

            from dotenv import load_dotenv

            from .provider_factory import get_llm_provider, invalidate_hf_provider

            await invalidate_hf_provider()
            load_dotenv(Path(__file__).resolve().parents[3] / ".env")
            new_provider = get_llm_provider()
            logger.info("HF 401: token refreshed from env, retrying request once")
            return await new_provider._request(
                messages, temperature, max_tokens, _retry_401=True
            )
        if last_error:
            raise last_error
        raise RuntimeError("No models in chain")

    async def _stream_response(
        self, client: httpx.AsyncClient, payload: Dict[str, Any]
    ) -> AsyncIterator[str]:
        payload["stream"] = True
        daily_budget.spend()
        self._cloud_request_count += 1
        async with client.stream("POST", HF_ROUTER_CHAT_URL, json=payload) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if not line or not line.startswith("data: "):
                    continue
                if line.strip() == "data: [DONE]":
                    break
                try:
                    data = json.loads(line[6:])
                    delta = data.get("choices", [{}])[0].get("delta", {})
                    if "content" in delta and delta["content"]:
                        yield delta["content"]
                except json.JSONDecodeError:
                    continue

    async def complete(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> str:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        return await self._request(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )

    async def complete_json(
        self,
        prompt: str,
        schema: Dict[str, Any],
        system_prompt: Optional[str] = None,
        temperature: float = 0.3,
        max_tokens: Optional[int] = None,
        max_retries: Optional[int] = None,
    ) -> Dict[str, Any]:
        if max_retries is None:
            max_retries = self._config.max_retries
        schema_text = json.dumps(schema, indent=2)
        tokens = max_tokens if max_tokens is not None else 2048
        instructions = [
            "/no_think\n"
            "You MUST respond with ONLY valid JSON matching this schema. "
            "No thinking, no markdown, no explanation, no text before or after. "
            "Start your response directly with the opening brace {.\n"
            f"SCHEMA:\n{schema_text}",
            "/no_think\n"
            "CRITICAL: Output ONLY a JSON object. No other text.\n"
            "- Start with { on the first character\n"
            "- End with } on the last character\n"
            "- No markdown code blocks\n"
            f"REQUIRED SCHEMA:\n{schema_text}",
            "/no_think\n"
            "OUTPUT FORMAT: Raw JSON only.\n"
            f"YOUR SCHEMA:\n{schema_text}\n"
            "BEGIN JSON OUTPUT:",
            "/no_think\n"
            "Reply with only a JSON object. Start with { and end with }. No other text.\n"
            f"SCHEMA:\n{schema_text}",
        ]
        last_raw_text = ""
        for attempt in range(max_retries + 1):
            instruction = instructions[min(attempt, len(instructions) - 1)]
            full_prompt = f"{prompt}\n\n{instruction}"
            temp = max(0.1, temperature - (attempt * 0.1))
            try:
                text = await self.complete(
                    prompt=full_prompt,
                    system_prompt=system_prompt,
                    temperature=temp,
                    max_tokens=tokens,
                )
                last_raw_text = text
                if not text or not text.strip():
                    continue
                result = _extract_json(text)
                self._is_loaded = True
                return result
            except json.JSONDecodeError as e:
                logger.warning("JSON attempt %d/%d failed: %s", attempt + 1, max_retries + 1, e)
                continue
            except httpx.HTTPError as e:
                # _request already walked the whole model chain; re-prompting won't help,
                # and masking this as a JSON error hides provider outages.
                logger.error("HF provider request failed: %s", e)
                raise RuntimeError(f"LLM provider unavailable: {e}") from e
            except LLMError:
                raise  # e.g. the daily budget is used up; re-prompting would only fail again
            except Exception as e:
                logger.error("JSON attempt %d error: %s", attempt + 1, e)
                continue
        raise json.JSONDecodeError(
            f"No valid JSON after {max_retries + 1} attempts.",
            last_raw_text[:300] if last_raw_text else "",
            0,
        )

    async def stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[str]:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        client = await self._ensure_client()
        payload = {
            "model": self._full_model_id(),
            "messages": messages,
            "temperature": temperature,
            "max_tokens": 4096,
            "stream": True,
            **_thinking_controls(self._current_model_id()),
        }
        async for chunk in self._stream_response(client, payload):
            yield chunk
        self._is_loaded = True

    async def initialize(self) -> bool:
        """No-op for HF (ready when token is set). Returns True if token present."""
        if not self._config.token:
            return False
        self._is_loaded = True
        return True

    def _fresh_verdict(self) -> Optional[bool]:
        """Health from the latest AI call, or None when there was none in the probe interval."""
        last = self._last_success_at if self._last_call_ok else self._last_failure_at
        if self._last_call_ok is None or last is None:
            return None
        return self._last_call_ok if time.monotonic() - last < HEALTH_PROBE_INTERVAL_SECONDS else None

    async def health_check(self) -> bool:
        """
        True only if the AI answered recently. Uses the latest AI call when it is fresh,
        otherwise sends a 5-token probe (one at a time, at most once per HEALTH_PROBE_INTERVAL_SECONDS).
        """
        if not self._config.token:
            return False
        verdict = self._fresh_verdict()
        if verdict is not None:
            return verdict
        async with self._probe_lock:
            verdict = self._fresh_verdict()  # another request may have probed meanwhile
            if verdict is not None:
                return verdict
            try:
                await asyncio.wait_for(
                    self.complete("Say ok", max_tokens=5, temperature=0.0),
                    timeout=HEALTH_PROBE_TIMEOUT_SECONDS,
                )
            except Exception as e:  # includes asyncio.TimeoutError
                if not isinstance(e, asyncio.TimeoutError):
                    logger.warning("HF health probe failed: %s", e)
                else:
                    self._record_outcome(error=TimeoutError(
                        f"health probe got no answer within {HEALTH_PROBE_TIMEOUT_SECONDS:.0f}s"
                    ))
                return False
            self._is_loaded = True
            self._health_checked_once = True
            return True

    @property
    def active_model(self) -> str:
        return self._active_model_name

    @property
    def is_loaded(self) -> bool:
        return self._is_loaded or self._health_checked_once

    def get_status(self) -> Dict[str, Any]:
        return {
            "loaded": self._is_loaded or self._health_checked_once,
            "active_model": self._active_model_name,
            "model_path": None,
            "cloud_request_count": self._cloud_request_count,
            "last_success_seconds_ago": _age(self._last_success_at),
            "last_failure_seconds_ago": _age(self._last_failure_at),
            "last_error": self._last_error,
            "config": {
                "provider": "hf",
                "model_chain": self._model_chain,
                "timeout": self._config.timeout_seconds,
            },
        }

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None
