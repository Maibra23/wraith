"""
In-memory session store for analysis results with TTL.
"""

from __future__ import annotations

import threading
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Dict, List, Optional

if TYPE_CHECKING:
    from backend.src.core.analyzer import AnalysisResult


class SessionStore:
    """In-memory session storage with TTL. Thread-safe."""

    def __init__(self, ttl_minutes: int = 60) -> None:
        self._sessions: Dict[str, "AnalysisResult"] = {}
        self._timestamps: Dict[str, datetime] = {}
        self.ttl = timedelta(minutes=ttl_minutes)
        self._lock = threading.Lock()

    def save(self, result: "AnalysisResult") -> str:
        """Save analysis result, return session_id."""
        with self._lock:
            self._sessions[result.session_id] = result
            self._timestamps[result.session_id] = datetime.now()
            return result.session_id

    def get(self, session_id: str) -> Optional["AnalysisResult"]:
        """Retrieve session if exists and not expired."""
        with self._lock:
            if session_id not in self._sessions:
                return None
            if datetime.now() - self._timestamps[session_id] > self.ttl:
                self._delete_unsafe(session_id)
                return None
            return self._sessions[session_id]

    def _delete_unsafe(self, session_id: str) -> bool:
        """Remove session. Caller must hold _lock."""
        if session_id in self._sessions:
            del self._sessions[session_id]
            del self._timestamps[session_id]
            return True
        return False

    def delete(self, session_id: str) -> bool:
        """Delete session. Returns True if session was present and removed."""
        with self._lock:
            return self._delete_unsafe(session_id)

    def cleanup_expired(self) -> int:
        """Remove all expired sessions. Returns count of sessions deleted."""
        now = datetime.now()
        with self._lock:
            expired = [
                sid for sid, ts in self._timestamps.items()
                if now - ts > self.ttl
            ]
            for sid in expired:
                self._delete_unsafe(sid)
            return len(expired)

    def list_sessions(self) -> List[str]:
        """Return list of non-expired session IDs."""
        now = datetime.now()
        with self._lock:
            return [
                sid for sid, ts in self._timestamps.items()
                if now - ts <= self.ttl
            ]
