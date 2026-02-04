"""
Unit tests for SessionStore.
"""

import time

from backend.src.core.analyzer import AnalysisResult, AnalysisStep
from backend.src.utils.session import SessionStore


def _make_result(session_id: str = "test-session-1") -> AnalysisResult:
    return AnalysisResult(
        session_id=session_id,
        success=True,
        current_step=AnalysisStep.EXPLANATION,
    )


def test_save_and_get():
    """Save result, retrieve by ID."""
    store = SessionStore(ttl_minutes=60)
    result = _make_result("sid-1")
    out_id = store.save(result)
    assert out_id == "sid-1"
    retrieved = store.get("sid-1")
    assert retrieved is not None
    assert retrieved.session_id == "sid-1"
    assert retrieved.success is True


def test_get_returns_none_for_unknown():
    """Unknown ID returns None."""
    store = SessionStore(ttl_minutes=60)
    assert store.get("nonexistent") is None
    store.save(_make_result("sid-2"))
    assert store.get("other") is None


def test_expired_session_returns_none():
    """After TTL, get returns None."""
    store = SessionStore(ttl_minutes=0)
    result = _make_result("sid-expire")
    store.save(result)
    time.sleep(0.01)
    retrieved = store.get("sid-expire")
    assert retrieved is None


def test_cleanup_removes_expired():
    """cleanup_expired removes old sessions."""
    store = SessionStore(ttl_minutes=0)
    store.save(_make_result("sid-a"))
    store.save(_make_result("sid-b"))
    time.sleep(0.01)
    count = store.cleanup_expired()
    assert count == 2
    assert store.get("sid-a") is None
    assert store.get("sid-b") is None
    assert store.list_sessions() == []


def test_delete_removes_session():
    """Delete works correctly."""
    store = SessionStore(ttl_minutes=60)
    store.save(_make_result("sid-del"))
    assert store.get("sid-del") is not None
    ok = store.delete("sid-del")
    assert ok is True
    assert store.get("sid-del") is None
    assert store.delete("sid-del") is False
    assert "sid-del" not in store.list_sessions()
