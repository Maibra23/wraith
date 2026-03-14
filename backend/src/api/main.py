"""
Main FastAPI application entry point.

Configures the API, includes routers, and handles startup/shutdown events.
"""

from pathlib import Path

from dotenv import load_dotenv

# Load .env from project root (parent of backend/)
load_dotenv(Path(__file__).resolve().parents[3] / ".env")

import asyncio
import os
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.exceptions import RequestValidationError
from slowapi.errors import RateLimitExceeded

from backend.src.api.dependencies import get_session_store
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
from backend.src.llm import get_llm_provider
from backend.src.llm.config import LocalLLMConfig
from backend.src.llm.provider_factory import _use_hf
from backend.src.llm.exceptions import LLMError
from backend.src.api.routes.analyze import router as analyze_router
from backend.src.api.routes.health import router as health_router
from backend.src.api.routes.llm import router as llm_router
from backend.src.utils.logging_config import setup_logging, get_logger

# Set up logging
setup_logging()
logger = get_logger(__name__)

# Get rate limit configuration
rate_limits = get_rate_limits()
logger.info(f"Rate limiting configured: {rate_limits}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting Wraith API...")
    if _use_hf():
        logger.info("LLM provider: HuggingFace serverless")
    else:
        llm_cfg = LocalLLMConfig.from_env()
        logger.info(
            "LLM provider: local | model_dir=%s primary=%s fallback=%s",
            llm_cfg.model_dir,
            llm_cfg.primary_model,
            llm_cfg.fallback_model,
        )
    provider = get_llm_provider()
    success = await provider.initialize()
    if success:
        logger.info("LLM initialized: active_model=%s", provider.active_model)
    else:
        logger.warning("LLM failed to initialize - degraded mode")
    app.state.start_time = time.time()

    # Periodic session cleanup every 5 minutes
    session_store = get_session_store()
    cleanup_interval_seconds = 60 * 5
    shutdown = asyncio.Event()

    async def cleanup_loop() -> None:
        while not shutdown.is_set():
            try:
                await asyncio.wait_for(shutdown.wait(), timeout=cleanup_interval_seconds)
            except asyncio.TimeoutError:
                deleted = session_store.cleanup_expired()
                if deleted:
                    logger.info("Periodic cleanup: removed %d expired sessions", deleted)

    cleanup_task = asyncio.create_task(cleanup_loop())

    yield

    logger.info("Shutting down...")
    shutdown.set()
    cleanup_task.cancel()
    try:
        await cleanup_task
    except asyncio.CancelledError:
        pass
    await provider.close()
    deleted_count = session_store.cleanup_expired()
    logger.info(f"Removed {deleted_count} expired sessions")
    logger.info("Shutdown complete")


# Environment configuration
ENV = os.getenv("ENV", "development")
IS_PRODUCTION = ENV == "production"

# Disable OpenAPI docs in production for security
docs_url = None if IS_PRODUCTION else "/docs"
redoc_url = None if IS_PRODUCTION else "/redoc"
openapi_url = None if IS_PRODUCTION else "/openapi.json"

app = FastAPI(
    title="Wraith API",
    description="Strategic Decision Intelligence",
    version="1.0.0",
    lifespan=lifespan,
    docs_url=docs_url,
    redoc_url=redoc_url,
    openapi_url=openapi_url,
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
# In production, restrict to specific origins; in development, allow localhost
_default_origins = "http://localhost:3000,http://127.0.0.1:3000"
_allowed_origins_str = os.getenv("ALLOWED_ORIGINS", _default_origins)
ALLOWED_ORIGINS = [origin.strip() for origin in _allowed_origins_str.split(",") if origin.strip()]

# Validate that we have allowed origins configured
if IS_PRODUCTION and not ALLOWED_ORIGINS:
    logger.warning("ALLOWED_ORIGINS not configured in production - CORS will block all requests")

logger.info(f"CORS allowed origins: {ALLOWED_ORIGINS}")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,  # Can be True when origins are explicitly listed
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-API-Key", "X-Request-ID"],
    expose_headers=["Content-Encoding", "X-RateLimit-Limit", "X-RateLimit-Remaining", "X-RateLimit-Reset", "Retry-After"],
)

# Include API routers
app.include_router(health_router)
app.include_router(analyze_router)
app.include_router(llm_router)


@app.options("/{full_path:path}", include_in_schema=False)
async def options_handler(full_path: str):
    """Handle OPTIONS preflight requests for any path."""
    return {"status": "ok"}


@app.get("/", summary="API Info")
async def root():
    """Root endpoint providing basic API information."""
    return {"name": "Wraith API", "version": "1.0.0", "docs": "/docs"}
