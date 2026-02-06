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

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from backend.src.api.dependencies import get_llm_client, get_session_store
from backend.src.api.middleware import (
    APIKeyAuthMiddleware,
    SecurityHeadersMiddleware,
    limiter,
    rate_limit_exceeded_handler,
    get_rate_limits,
)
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

# Add rate limit exceeded handler
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)

# Add security headers middleware
app.add_middleware(SecurityHeadersMiddleware)

# Add API key authentication middleware
# Note: Disabled if API_KEYS environment variable is not set (development mode)
app.add_middleware(APIKeyAuthMiddleware)

# Configure CORS
origins = [
    "http://localhost:3000",  # Frontend development server
    os.getenv("FRONTEND_URL", ""), # Frontend production URL
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=[str(origin) for origin in origins if origin],  # Allow specific origins
    allow_credentials=True,
    allow_methods=["GET", "POST"],  # Only allow methods we actually use
    allow_headers=["Content-Type", "Authorization"],  # Restrict to necessary headers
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


@app.get("/health", response_model=HealthResponse, summary="Health Check")
@limiter.limit(rate_limits["health"])
async def health_check(request: Request, response: Response) -> HealthResponse:
    """Check API and LLM health."""
    llm_client = get_llm_client()
    llm_healthy = await llm_client.health_check()
    uptime = int(time.time() - request.app.state.start_time)
    return HealthResponse(
        status="healthy" if llm_healthy else "degraded",
        qwen=llm_healthy,  # Assuming Qwen is the primary LLM client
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
