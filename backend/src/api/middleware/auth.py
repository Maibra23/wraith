"""API authentication middleware using API keys."""

import hmac
import os
from typing import Optional

from fastapi import HTTPException, Security, status
from fastapi.security import APIKeyHeader
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from ...utils.logging_config import get_logger, get_security_logger

logger = get_logger(__name__)
security_logger = get_security_logger()

# API Key header scheme
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

# Public endpoints that don't require authentication
PUBLIC_ENDPOINTS = {
    "/",
    "/health",
    "/health/live",  # Fly's machine check: no API key, no AI call
    "/docs",
    "/openapi.json",
    "/redoc",
}


def get_valid_api_keys() -> set[str]:
    """
    Get list of valid API keys from environment.

    Supports multiple API keys separated by commas.
    For production, use a database or secret manager.

    Returns:
        Set of valid API keys

    Environment:
        API_KEYS: Comma-separated list of valid API keys (e.g. "key1,key2,key3")
        API_KEY:  Single key (used if API_KEYS is not set)
    """
    api_keys_env = os.getenv("API_KEYS", "").strip()
    if api_keys_env:
        keys = {key.strip() for key in api_keys_env.split(",") if key.strip()}
    else:
        single = os.getenv("API_KEY", "").strip()
        keys = {single} if single else set()

    if not keys:
        logger.warning("No API_KEYS or API_KEY configured - authentication is disabled!")
        return set()
    logger.info(f"Loaded {len(keys)} API key(s) from environment")
    return keys


# Load API keys at module import
VALID_API_KEYS = get_valid_api_keys()


def _constant_time_api_key_valid(provided: str) -> bool:
    """Compare provided key against valid keys in constant time to prevent timing attacks."""
    return any(hmac.compare_digest(provided, k) for k in VALID_API_KEYS)


async def verify_api_key(api_key: Optional[str] = Security(api_key_header)) -> str:
    """
    Dependency to verify API key from X-API-Key header.

    Args:
        api_key: API key from request header

    Returns:
        The validated API key

    Raises:
        HTTPException: 401 if API key is missing or invalid

    Usage:
        @app.get("/protected")
        async def protected_route(api_key: str = Depends(verify_api_key)):
            return {"message": "Authenticated!"}
    """
    # If no API keys configured, allow all requests (development mode)
    if not VALID_API_KEYS:
        logger.debug("No API keys configured - allowing unauthenticated access")
        return "dev-mode"

    # Check if API key was provided
    if not api_key:
        security_logger.warning("Authentication failed: No API key provided")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key required. Provide X-API-Key header.",
            headers={"WWW-Authenticate": "ApiKey"},
        )

    # Verify API key (constant-time comparison to prevent timing attacks)
    if not _constant_time_api_key_valid(api_key):
        security_logger.warning(f"Authentication failed: Invalid API key attempted (key: {api_key[:8]}...)")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
            headers={"WWW-Authenticate": "ApiKey"},
        )

    logger.debug(f"Authentication successful for API key: {api_key[:8]}...")
    return api_key


def get_allowed_origins() -> set[str]:
    """Get allowed CORS origins from environment."""
    origins_env = os.getenv("ALLOWED_ORIGINS", "").strip()
    if origins_env:
        return {o.strip().rstrip("/") for o in origins_env.split(",") if o.strip()}
    return set()


# Load allowed origins at module import
ALLOWED_ORIGINS = get_allowed_origins()


def _is_trusted_origin(request: Request) -> bool:
    """Check if request comes from a trusted origin (frontend)."""
    origin = request.headers.get("origin", "").rstrip("/")
    referer = request.headers.get("referer", "")

    # Check Origin header first
    if origin and origin in ALLOWED_ORIGINS:
        return True

    # Check Referer header as fallback
    for allowed in ALLOWED_ORIGINS:
        if referer.startswith(allowed):
            return True

    return False


class APIKeyAuthMiddleware(BaseHTTPMiddleware):
    """
    Middleware to enforce API key authentication on all non-public endpoints.

    Public endpoints (/, /health, /docs, etc.) are accessible without authentication.
    Requests from trusted origins (ALLOWED_ORIGINS) are allowed without API key.
    All other endpoints require a valid X-API-Key header.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        # Let CORS preflight through without auth
        if request.method == "OPTIONS":
            return await call_next(request)
        # Check if endpoint is public
        if request.url.path in PUBLIC_ENDPOINTS:
            return await call_next(request)

        # If no API keys configured, allow (development mode)
        if not VALID_API_KEYS:
            logger.debug(f"No API keys configured - allowing access to {request.url.path}")
            return await call_next(request)

        # Allow requests from trusted origins (frontend) without API key
        if _is_trusted_origin(request):
            logger.debug(f"Trusted origin request to {request.url.path}")
            return await call_next(request)

        # Check for API key in header
        api_key = request.headers.get("X-API-Key")

        if not api_key:
            client_host = request.client.host if request.client else "unknown"
            security_logger.warning(
                f"Blocked unauthenticated request to {request.url.path} from {client_host}"
            )
            return Response(
                content='{"detail":"API key required. Provide X-API-Key header."}',
                status_code=401,
                media_type="application/json",
                headers={"WWW-Authenticate": "ApiKey"},
            )

        # Verify API key (constant-time comparison to prevent timing attacks)
        if not _constant_time_api_key_valid(api_key):
            client_host = request.client.host if request.client else "unknown"
            security_logger.warning(
                f"Blocked request with invalid API key to {request.url.path} "
                f"from {client_host} (key: {api_key[:8]}...)"
            )
            return Response(
                content='{"detail":"Invalid API key"}',
                status_code=401,
                media_type="application/json",
                headers={"WWW-Authenticate": "ApiKey"},
            )

        # API key is valid, proceed
        logger.debug(f"Authenticated request to {request.url.path} (key: {api_key[:8]}...)")
        response = await call_next(request)
        return response
