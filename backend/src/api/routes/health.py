"""Health check endpoint with LLM status."""

from fastapi import APIRouter, Request, Response

from backend.src.api.middleware import limiter, get_rate_limits
from backend.src.llm import get_llm_provider

router = APIRouter(tags=["Health"])
rate_limits = get_rate_limits()


@router.get("/health")
@limiter.limit(rate_limits["health"])
async def health_check(request: Request, response: Response):
    provider = get_llm_provider()
    llm_status = provider.get_status()
    llm_healthy = await provider.health_check()

    if llm_healthy:
        status = "healthy"
    elif provider.is_loaded:
        status = "degraded"
    else:
        status = "unhealthy"

    return {
        "status": status,
        "llm": {
            "healthy": llm_healthy,
            "loaded": llm_status["loaded"],
            "active_model": llm_status["active_model"],
            "config": llm_status["config"],
        },
        "version": "1.0.0",
    }


@router.get("/health/llm")
@limiter.limit(rate_limits["health"])
async def llm_status(request: Request, response: Response):
    provider = get_llm_provider()
    return provider.get_status()
