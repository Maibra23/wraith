"""
Simple in-memory cache with TTL for analysis and LLM responses.
"""

import threading
from dataclasses import dataclass
from time import time
from typing import Any, Optional

# TTL in seconds
TTL_ANALYSIS_RESULT = 60 * 60  # 1 hour
TTL_LLM_RESPONSE = 60 * 10  # 10 minutes
TTL_EXAMPLE_RESULT = 60 * 60 * 24 * 7  # 1 week; examples are fixed text with a fixed answer


@dataclass
class CacheEntry:
    """Single cache entry with expiration."""
    value: Any
    expires_at: float


class SimpleCache:
    """
    In-memory cache with TTL.
    Thread-safe for single-process use; not for multi-worker.
    """

    def __init__(self) -> None:
        self._store: dict[str, CacheEntry] = {}
        self._lock = threading.Lock()

    def get(self, key: str) -> Optional[Any]:
        """Return value if key exists and not expired, else None."""
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            if time() >= entry.expires_at:
                del self._store[key]
                return None
            return entry.value

    def set(self, key: str, value: Any, ttl: int) -> None:
        """Store value with TTL in seconds."""
        with self._lock:
            self._store[key] = CacheEntry(value=value, expires_at=time() + ttl)

    def delete(self, key: str) -> None:
        """Remove key if present."""
        with self._lock:
            self._store.pop(key, None)


# Module-level singleton for analysis/response caching
_analysis_cache: Optional[SimpleCache] = None


def get_analysis_cache() -> SimpleCache:
    """Return the singleton analysis cache instance."""
    global _analysis_cache
    if _analysis_cache is None:
        _analysis_cache = SimpleCache()
    return _analysis_cache
