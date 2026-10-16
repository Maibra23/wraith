"""Health check endpoint with LLM status."""

import os
from fastapi import APIRouter, Request, Response

from backend.src.api.middleware import limiter, get_rate_limits
from backend.src.llm import get_llm_provider

router = APIRouter(tags=["Health"])
rate_limits = get_rate_limits()


@router.get("/health/live")
async def liveness():
    """Machine check for Fly (every 30s): the server answers. Never calls the AI, so it costs nothing."""
    return {"status": "ok"}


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
            # Why the AI is failing (e.g. HTTP 402 out of credits); None when it answered last
            "last_error": None if llm_healthy else llm_status.get("last_error"),
        },
        "version": "1.0.0",
    }


@router.get("/health/llm")
@limiter.limit(rate_limits["health"])
async def llm_status(request: Request, response: Response):
    provider = get_llm_provider()
    return provider.get_status()


@router.get("/health/analytics")
@limiter.limit(rate_limits["health"])
async def analytics_health(request: Request, response: Response):
    """Verify Supabase analytics connection (env + service key)."""
    analytics_enabled = os.environ.get("ANALYTICS_ENABLED", "false").lower() == "true"
    from backend.src.analytics.client import (
        get_analytics_client,
        SUPABASE_AVAILABLE,
    )

    has_url = bool(os.environ.get("SUPABASE_URL"))
    has_key = bool(os.environ.get("SUPABASE_SERVICE_KEY"))
    client = get_analytics_client()
    configured = client.enabled
    connection_ok = False
    error = getattr(client, "_init_error", None)
    if configured:
        try:
            # Optional: verify read access if analytics schema is exposed in Supabase API settings
            client._client.schema("analytics").from_("events").select("event_id").limit(1).execute()
            connection_ok = True
            error = None
        except Exception as e:
            err_str = str(e)
            # PGRST106 = schema not exposed; service key still works for RPCs
            if "PGRST106" in err_str or "Invalid schema" in err_str:
                connection_ok = True  # Key valid; only table read requires exposed schema
                error = None
            else:
                error = err_str
    elif not configured and has_url and has_key and SUPABASE_AVAILABLE:
        error = getattr(client, "_init_error", None) or "Client init failed (no detail)"
    return {
        "analytics_enabled": analytics_enabled,
        "supabase_package_available": SUPABASE_AVAILABLE,
        "has_supabase_url": has_url,
        "has_supabase_service_key": has_key,
        "client_configured": configured,
        "supabase_connection_ok": connection_ok,
        "error": error,
    }
