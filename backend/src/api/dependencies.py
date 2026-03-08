"""
Dependency injection for FastAPI application.

Provides singleton instances of core application components using functools.lru_cache.
"""

from functools import lru_cache

from backend.src.core.analyzer import Analyzer
from backend.src.llm import (
    LocalLLMProvider,
    LLMService,
    get_llm_provider,
    get_initialized_provider,
)
from backend.src.solvers.factory import HybridSolverFactory, SolverFactory
from backend.src.solvers.llm_solver import LLMSolver
from backend.src.utils.session import SessionStore
from backend.src.verifiers.equilibrium_verifier import EquilibriumVerifier


@lru_cache()
def get_solver_factory() -> SolverFactory:
    """Provides a singleton deterministic-only solver factory."""
    return SolverFactory()


@lru_cache()
def get_verifier() -> EquilibriumVerifier:
    """Provides a singleton equilibrium verifier."""
    return EquilibriumVerifier()


@lru_cache()
def get_session_store() -> SessionStore:
    """Provides a singleton session store."""
    return SessionStore(ttl_minutes=60)


def get_provider() -> LocalLLMProvider:
    """Provides the singleton local LLM provider."""
    return get_llm_provider()


async def get_llm_service() -> LLMService:
    """Provides LLM service with initialized local provider."""
    provider = await get_initialized_provider()
    return LLMService(provider)


async def get_analyzer() -> Analyzer:
    """Provides analyzer engine with HybridSolverFactory (deterministic + LLM fallback)."""
    provider = await get_initialized_provider()
    llm_solver = LLMSolver(provider)
    hybrid_factory = HybridSolverFactory(llm_solver)
    return Analyzer(
        llm_service=LLMService(provider),
        solver_factory=hybrid_factory,
        verifier=get_verifier(),
        session_store=get_session_store(),
    )
