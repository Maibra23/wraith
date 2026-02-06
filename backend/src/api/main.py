"""
Main FastAPI application entry point.

Configures the API, includes routers, and handles startup/shutdown events.
"""

from pathlib import Path

from dotenv import load_dotenv

# Load .env from project root (parent of backend/)
load_dotenv(Path(__file__).resolve().parents[3] / ".env")

import os
import time

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.exceptions import RequestValidationError
from slowapi.errors import RateLimitExceeded

from backend.src.api.dependencies import get_llm_client, get_session_store
from backend.src.api.middleware import (
    APIKeyAuthMiddleware,
    SecurityHeadersMiddleware,
    limiter,
    get_rate_limits,
    request_id_middleware,
    validation_error_handler,
    session_not_found_handler,
    rate_limit_handler,
    llm_error_handler,
    http_exception_handler,
    generic_exception_handler,
)
from backend.src.api.middleware.error_handler import SessionNotFoundError
from backend.src.llm.exceptions import LLMError
from backend.src.api.routes.analyze import router as analyze_router
from backend.src.models.responses import HealthResponse
from backend.src.utils.logging_config import setup_logging, get_logger

# Set up logging
setup_logging()
logger = get_logger(__name__)

# Get rate limit configuration
rate_limits = get_rate_limits()
logger.info(f"Rate limiting configured: {rate_limits}")

app = FastAPI(
    title="Wraith API",
    version="1.0.0",
    description="Game Theory Analysis API",
)

# Add rate limiter state to app
app.state.limiter = limiter

# Request ID middleware (runs first so request_id is set for all error responses)
app.middleware("http")(request_id_middleware)

# Compress JSON and other responses (gzip)
app.add_middleware(GZipMiddleware, minimum_size=500)

# Centralized error handlers (consistent format with request_id)
app.add_exception_handler(RequestValidationError, validation_error_handler)
app.add_exception_handler(SessionNotFoundError, session_not_found_handler)
app.add_exception_handler(RateLimitExceeded, rate_limit_handler)
app.add_exception_handler(LLMError, llm_error_handler)
app.add_exception_handler(HTTPException, http_exception_handler)
app.add_exception_handler(Exception, generic_exception_handler)

# Add security headers middleware
app.add_middleware(SecurityHeadersMiddleware)

# Add API key authentication middleware
# Note: Disabled if API_KEYS environment variable is not set (development mode)
app.add_middleware(APIKeyAuthMiddleware)

# Configure CORS for frontend
origins = [
    "http://localhost:3000",  # Frontend development server
    os.getenv("FRONTEND_URL", ""),  # Frontend production URL
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=[str(o) for o in origins if o],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
    expose_headers=["Content-Encoding"],
)

# Include API routers
app.include_router(analyze_router)

@app.on_event("startup")
async def startup_event():
    """Application startup event: verify LLM connection."""
    logger.info("API startup: Verifying LLM connection...")
    llm_client = get_llm_client()
    try:
        if not await llm_client.health_check():
            logger.warning("LLM client health check failed at startup")
        else:
            logger.info("LLM client health check passed")
    except Exception as e:
        logger.error(f"LLM client health check raised an exception: {e}", exc_info=True)
    logger.info("API startup complete")
    app.state.start_time = time.time()

@app.on_event("shutdown")
async def shutdown_event():
    """Application shutdown event: cleanup sessions."""
    logger.info("API shutdown: Cleaning up expired sessions...")
    session_store = get_session_store()
    deleted_count = session_store.cleanup_expired()
    logger.info(f"API shutdown: Removed {deleted_count} expired sessions")
    logger.info("API shutdown complete")


def _uptime_seconds(request: Request) -> int:
    start = getattr(request.app.state, "start_time", None)
    return int(time.time() - start) if start is not None else 0


@app.get("/health", response_model=HealthResponse, summary="Health Check (lightweight)")
@limiter.limit(rate_limits["health"])
async def health_check(request: Request, response: Response) -> HealthResponse:
    """Lightweight health check; does not call LLM. Use GET /health/llm for full check."""
    return HealthResponse(
        status="healthy",
        qwen=True,
        uptime_seconds=_uptime_seconds(request),
    )


@app.get("/health/llm", response_model=HealthResponse, summary="Health Check (with LLM)")
@limiter.limit(rate_limits["health"])
async def health_check_llm(request: Request, response: Response) -> HealthResponse:
    """Full health check including LLM connectivity."""
    llm_client = get_llm_client()
    llm_healthy = await llm_client.health_check()
    uptime = _uptime_seconds(request)
    return HealthResponse(
        status="healthy" if llm_healthy else "degraded",
        qwen=llm_healthy,
        uptime_seconds=uptime,
    )


@app.get("/", summary="API Info")
async def root():
    """Root endpoint providing basic API information."""
    return {
        "title": app.title,
        "version": app.version,
        "description": app.description,
        "documentation": "/docs",
        "health_check": "/health",
    }
