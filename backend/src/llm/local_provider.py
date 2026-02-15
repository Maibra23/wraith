"""Local LLM provider using llama-cpp-python."""

from __future__ import annotations
import asyncio
import json
import logging
import re
import subprocess
import queue
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, AsyncIterator, Dict, List, Optional

from llama_cpp import Llama
from .base import LLMBase
from .config import LocalLLMConfig, get_config

logger = logging.getLogger(__name__)


def _rocm_used_total(stdout: str) -> tuple[float, float]:
    """Parse rocm-smi --showmeminfo vram --csv for used/total MB. Returns (used_mb, total_mb)."""
    lines = [l.strip() for l in stdout.strip().split("\n") if l.strip()]
    if len(lines) < 2:
        raise ValueError("Not enough lines")
    # First line header, second line values (e.g. "card0, 1234, 8192")
    parts = lines[1].split(",")
    if len(parts) >= 3:
        return float(parts[1].strip()), float(parts[2].strip())
    raise ValueError("Unexpected rocm-smi format")


class LocalLLMProvider(LLMBase):
    """Local LLM provider with primary + fallback model support."""

    def __init__(self, config: Optional[LocalLLMConfig] = None):
        self.config = config or get_config()
        self._model: Optional[Llama] = None
        self._active_model_path: Optional[Path] = None
        self._active_model_name: str = "none"
        self._executor = ThreadPoolExecutor(max_workers=1)
        self._load_lock = asyncio.Lock()
        self._is_loaded = False

    async def initialize(self) -> bool:
        """Initialize LLM. Tries primary, falls back to fallback model."""
        async with self._load_lock:
            if self._is_loaded:
                return True

            valid, msg = self.config.validate()
            if not valid:
                logger.error(f"Config validation failed: {msg}")
                return False

            # Try primary model
            if self.config.primary_model_path.exists():
                logger.info(f"Loading primary model: {self.config.primary_model}")
                if await self._load_model(self.config.primary_model_path):
                    self._active_model_name = self.config.primary_model
                    self._is_loaded = True
                    logger.info("Primary model loaded successfully")
                    return True
                logger.warning("Primary model failed, trying fallback")

            # Try fallback model
            if self.config.fallback_model_path.exists():
                logger.info(f"Loading fallback model: {self.config.fallback_model}")
                if await self._load_model(self.config.fallback_model_path):
                    self._active_model_name = self.config.fallback_model
                    self._is_loaded = True
                    logger.info("Fallback model loaded successfully")
                    return True

            logger.error("All models failed to load")
            return False

    _gpu_total_bytes: Optional[int] = None  # cached total VRAM

    def _get_gpu_total_bytes(self) -> Optional[int]:
        """Get total dedicated GPU VRAM in bytes. Windows: registry; Linux: nvidia-smi or rocm-smi. Cached after first call."""
        if self._gpu_total_bytes is not None:
            return self._gpu_total_bytes
        if sys.platform != "win32":
            return self._get_gpu_total_bytes_linux()
        try:
            ps = (
                '$p = "HKLM:\\SYSTEM\\ControlSet001\\Control\\Class\\{4d36e968-e325-11ce-bfc1-08002be10318}"; '
                'Get-ChildItem $p -EA SilentlyContinue | ForEach-Object { '
                '$v = (Get-ItemProperty $_.PSPath -EA SilentlyContinue)."HardwareInformation.qwMemorySize"; '
                'if ($v -and $v -gt 0) { Write-Host $v; break } }'
            )
            result = subprocess.run(
                ["powershell.exe", "-NoProfile", "-Command", ps],
                capture_output=True, text=True, timeout=10,
            )
            if result.returncode == 0 and result.stdout.strip():
                self._gpu_total_bytes = int(result.stdout.strip())
                logger.info(f"GPU total VRAM: {self._gpu_total_bytes / 1e9:.1f} GB")
                return self._gpu_total_bytes
        except Exception as e:
            logger.debug(f"Failed to get GPU total VRAM: {e}")
        return None

    def _get_gpu_total_bytes_linux(self) -> Optional[int]:
        """Linux: nvidia-smi (NVIDIA) or rocm-smi (AMD ROCm). Used when not on Windows."""
        for cmd, parse in [
            (["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"], lambda s: int(float(s.strip().split("\n")[0].strip()) * 1e6)),
            (["rocm-smi", "--showmeminfo", "vram", "--csv"], lambda s: int(s.strip().split("\n")[1].split(",")[1].strip()) * 1024 if "\n" in s else None),
        ]:
            try:
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
                if result.returncode == 0 and result.stdout.strip():
                    val = parse(result.stdout)
                    if val and val > 0:
                        self._gpu_total_bytes = val
                        logger.info(f"GPU total VRAM: {val / 1e9:.1f} GB")
                        return self._gpu_total_bytes
            except (FileNotFoundError, IndexError, ValueError, TypeError):
                pass
            except Exception as e:
                logger.debug(f"Linux GPU total check failed ({cmd[0]}): {e}")
        return None

    def _get_gpu_usage(self) -> Optional[float]:
        """Return current GPU VRAM usage as a fraction (0.0-1.0). Windows: perf counters; Linux: nvidia-smi or rocm-smi."""
        if sys.platform != "win32":
            return self._get_gpu_usage_linux()
        # Windows GPU performance counters (works for AMD Radeon + NVIDIA)
        try:
            ps = (
                "$s = (Get-Counter '\\GPU Adapter Memory(*)\\Dedicated Usage' -EA Stop).CounterSamples; "
                "$m = ($s | Measure-Object -Property CookedValue -Maximum).Maximum; "
                "Write-Host ([math]::Round($m))"
            )
            result = subprocess.run(
                ["powershell.exe", "-NoProfile", "-Command", ps],
                capture_output=True, text=True, timeout=10,
            )
            if result.returncode == 0 and result.stdout.strip():
                used_bytes = float(result.stdout.strip())
                total_bytes = self._get_gpu_total_bytes()
                if total_bytes and total_bytes > 0:
                    usage = used_bytes / total_bytes
                    logger.debug(f"GPU VRAM: {used_bytes / 1e9:.1f}GB / {total_bytes / 1e9:.1f}GB ({usage:.0%})")
                    return usage
        except Exception as e:
            logger.debug(f"Windows GPU counter check failed: {e}")

        # Fallback: nvidia-smi (NVIDIA-only)
        try:
            result = subprocess.run(
                ["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=5,
            )
            if result.returncode == 0:
                used, total = result.stdout.strip().split("\n")[0].split(",")
                return float(used.strip()) / float(total.strip())
        except FileNotFoundError:
            pass
        except Exception as e:
            logger.debug(f"nvidia-smi check failed: {e}")

        return None

    def _get_gpu_usage_linux(self) -> Optional[float]:
        """Linux: nvidia-smi or rocm-smi to get used/total VRAM ratio."""
        for cmd, parse in [
            (["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"], lambda s: tuple(float(x.strip()) for x in s.strip().split("\n")[0].split(","))),
            (["rocm-smi", "--showmeminfo", "vram", "--csv"], _rocm_used_total),
        ]:
            try:
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
                if result.returncode == 0 and result.stdout.strip():
                    used, total = parse(result.stdout)
                    if total and total > 0:
                        return used / total
            except (FileNotFoundError, ValueError, TypeError):
                pass
            except Exception as e:
                logger.debug(f"Linux GPU usage check failed: {e}")
        return None

    def _safe_gpu_layers(self) -> int:
        """Return the configured GPU layers, or 0 if GPU usage already exceeds the cap."""
        if self.config.n_gpu_layers == 0:
            return 0
        usage = self._get_gpu_usage()
        if usage is not None and usage >= self.config.max_gpu_usage:
            logger.warning(f"GPU VRAM usage {usage:.0%} >= {self.config.max_gpu_usage:.0%} cap, loading on CPU")
            return 0
        return self.config.n_gpu_layers

    async def _load_model(self, model_path: Path) -> bool:
        """Load a specific model. Tries GPU first (respecting VRAM cap), falls back to CPU."""
        gpu_layers = self._safe_gpu_layers()

        # Try with GPU layers (if allowed)
        if gpu_layers != 0:
            if await self._try_load(model_path, gpu_layers):
                return True
            logger.warning(f"GPU load failed for {model_path.name}, retrying with CPU-only")

        # Fallback: CPU only
        return await self._try_load(model_path, n_gpu_layers=0)

    async def _try_load(self, model_path: Path, n_gpu_layers: int) -> bool:
        """Attempt to load model with specific GPU layer count."""
        mode = "CPU-only" if n_gpu_layers == 0 else f"{n_gpu_layers} GPU layers"
        try:
            def _load():
                return Llama(
                    model_path=str(model_path),
                    n_ctx=self.config.n_ctx,
                    n_gpu_layers=n_gpu_layers,
                    n_batch=self.config.n_batch,
                    n_threads=self.config.n_threads,
                    verbose=False,
                )

            loop = asyncio.get_event_loop()
            self._model = await asyncio.wait_for(
                loop.run_in_executor(self._executor, _load),
                timeout=self.config.load_timeout_seconds
            )
            self._active_model_path = model_path
            logger.info(f"Model loaded ({mode}): {model_path.name}")
            return True
        except asyncio.TimeoutError:
            logger.error(f"Model load timeout ({mode}) after {self.config.load_timeout_seconds}s: {model_path.name}")
            return False
        except Exception as e:
            logger.error(f"Model load failed ({mode}): {e}")
            return False

    async def complete(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> str:
        """Generate a completion."""
        if not self._is_loaded:
            await self.initialize()
        if self._model is None:
            raise RuntimeError("No model loaded")

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        temp = temperature if temperature is not None else self.config.temperature
        max_tok = max_tokens if max_tokens is not None else self.config.max_tokens

        def _generate():
            response = self._model.create_chat_completion(
                messages=messages,
                temperature=temp,
                max_tokens=max_tok,
                top_p=self.config.top_p,
                top_k=self.config.top_k,
                repeat_penalty=self.config.repeat_penalty,
            )
            return response["choices"][0]["message"]["content"]

        try:
            loop = asyncio.get_event_loop()
            result = await asyncio.wait_for(
                loop.run_in_executor(self._executor, _generate),
                timeout=self.config.inference_timeout_seconds
            )
            return self._strip_think_tags(result.strip()) if result else ""
        except asyncio.TimeoutError:
            raise RuntimeError("Inference timeout")

    async def complete_json(
        self,
        prompt: str,
        schema: Dict[str, Any],
        system_prompt: Optional[str] = None,
        temperature: float = 0.3,
    ) -> Dict[str, Any]:
        """Generate JSON completion matching schema."""
        schema_text = json.dumps(schema, indent=2)
        json_instruction = (
            "/no_think\n"  # Disable Qwen3 thinking mode for JSON output
            "You MUST respond with ONLY valid JSON matching this schema. "
            "No thinking, no markdown, no explanation, no text before or after. "
            "Start your response directly with the opening brace {.\n"
            f"SCHEMA:\n{schema_text}"
        )
        full_prompt = f"{prompt}\n\n{json_instruction}"
        text = await self.complete(
            prompt=full_prompt,
            system_prompt=system_prompt,
            temperature=min(temperature, 0.3),
            max_tokens=2048,
        )
        return self._extract_json(text)

    async def stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None,
    ) -> AsyncIterator[str]:
        """Stream completion tokens."""
        if not self._is_loaded:
            await self.initialize()
        if self._model is None:
            raise RuntimeError("No model loaded")

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        temp = temperature if temperature is not None else self.config.temperature
        q: queue.Queue = queue.Queue()

        def _run_stream():
            try:
                for chunk in self._model.create_chat_completion(
                    messages=messages,
                    temperature=temp,
                    max_tokens=self.config.max_tokens,
                    stream=True,
                ):
                    delta = chunk["choices"][0].get("delta", {})
                    if content := delta.get("content", ""):
                        q.put(content)
            finally:
                q.put(None)

        loop = asyncio.get_event_loop()
        future = self._executor.submit(_run_stream)

        while True:
            token = await loop.run_in_executor(None, q.get)
            if token is None:
                break
            yield token
        future.result()

    async def health_check(self) -> bool:
        """Check if model is loaded and working."""
        if not self._is_loaded:
            try:
                return await self.initialize()
            except Exception:
                return False
        try:
            await self.complete("Say ok", max_tokens=5, temperature=0)
            return True
        except Exception:
            return False

    async def close(self) -> None:
        """Clean up resources."""
        self._executor.shutdown(wait=False)
        self._model = None
        self._is_loaded = False

    @property
    def active_model(self) -> str:
        return self._active_model_name

    @property
    def is_loaded(self) -> bool:
        return self._is_loaded

    def get_status(self) -> Dict[str, Any]:
        return {
            "loaded": self._is_loaded,
            "active_model": self._active_model_name,
            "model_path": str(self._active_model_path) if self._active_model_path else None,
            "config": {
                "n_ctx": self.config.n_ctx,
                "n_gpu_layers": self.config.n_gpu_layers,
                "temperature": self.config.temperature,
                "max_tokens": self.config.max_tokens,
            }
        }

    @staticmethod
    def _strip_think_tags(text: str) -> str:
        """Remove Qwen3 <think>...</think> reasoning traces from output."""
        if not text:
            return text
        # Remove complete thinking blocks
        cleaned = re.sub(r"<think>[\s\S]*?</think>\s*", "", text).strip()
        # Handle unclosed <think> tag (model cut off mid-thought)
        if cleaned.startswith("<think>"):
            # Find the first non-think content
            for marker in ("\n## ", "\n# ", "\n**"):
                idx = cleaned.find(marker)
                if idx >= 0:
                    cleaned = cleaned[idx:].strip()
                    break
            else:
                # No recognizable content start, just strip the tag
                cleaned = re.sub(r"^<think>[^<]*", "", cleaned).strip()
        return cleaned

    def _extract_json(self, text: str) -> Dict[str, Any]:
        """Extract JSON from model output, handling Qwen3 thinking tags."""
        text = text.strip()
        
        # Remove Qwen3 thinking tags if present
        # Pattern: <think>...</think> at start of response
        think_pattern = r"<think>[\s\S]*?</think>\s*"
        text = re.sub(think_pattern, "", text).strip()
        
        # Also remove incomplete thinking tags (model may not close them)
        if text.startswith("<think>"):
            # Find end of thinking section or first JSON
            think_end = text.find("</think>")
            json_start = text.find("{")
            if think_end >= 0:
                text = text[think_end + 8:].strip()
            elif json_start >= 0:
                text = text[json_start:]
        
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        for pattern in [r"```json\s*([\s\S]*?)\s*```", r"```\s*([\s\S]*?)\s*```"]:
            if match := re.search(pattern, text):
                try:
                    return json.loads(match.group(1))
                except json.JSONDecodeError:
                    continue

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
                            return json.loads(text[start:i+1])
                        except json.JSONDecodeError:
                            break

        raise json.JSONDecodeError("No valid JSON found", text, 0)


_provider: Optional[LocalLLMProvider] = None


def get_llm_provider() -> LocalLLMProvider:
    global _provider
    if _provider is None:
        _provider = LocalLLMProvider()
    return _provider


async def get_initialized_provider() -> LocalLLMProvider:
    provider = get_llm_provider()
    if not provider.is_loaded:
        await provider.initialize()
    return provider
