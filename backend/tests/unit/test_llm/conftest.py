"""Pytest configuration for LLM tests: ensure backend/src is on PYTHONPATH."""
import sys
from pathlib import Path

_root = Path(__file__).resolve().parents[3]
_src = _root / "src"
if str(_src) not in sys.path:
    sys.path.insert(0, str(_src))
