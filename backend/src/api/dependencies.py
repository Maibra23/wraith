"""
Dependency injection for FastAPI application.

Provides singleton instances of core application components using functools.lru_cache.
"""

from functools import lru_cache

from backend.src.core.analyzer import Analyzer
from backend.src.llm import get_llm_client as _get_llm_client
from backend.src.llm.base import LLMBase
from backend.src.llm.service import LLMService
from backend.src.solvers.factory import SolverFactory
from backend.src.utils.session import SessionStore
from backend.src.verifiers.equilibrium_verifier import EquilibriumVerifier


@lru_cache()
def get_llm_client() -> LLMBase:
    """Provides a singleton LLM client. Uses HuggingFace when HF_TOKEN is set, else Ollama (QwenClient)."""
    return _get_llm_client()


@lru_cache()
def get_llm_service() -> LLMService:
    """Provides a singleton LLM service."""
    return LLMService(client=get_llm_client())


@lru_cache()
def get_solver_factory() -> SolverFactory:
    """Provides a singleton solver factory."""
    return SolverFactory()


@lru_cache()
def get_verifier() -> EquilibriumVerifier:
    """Provides a singleton equilibrium verifier."""
    return EquilibriumVerifier()


@lru_cache()
def get_session_store() -> SessionStore:
    """Provides a singleton session store."""
    # TODO: Configure TTL based on environment variables
    return SessionStore(ttl_minutes=60)


@lru_cache()
def get_analyzer() -> Analyzer:
    """Provides a singleton analyzer engine."""
    return Analyzer(
        llm_service=get_llm_service(),
        solver_factory=get_solver_factory(),
        verifier=get_verifier(),
        session_store=get_session_store(),
    )
