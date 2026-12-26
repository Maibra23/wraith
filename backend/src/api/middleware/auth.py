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

IS_PRODUCTION = os.getenv("ENV", "development") == "production"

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

# The site's own routes. The browser calls them straight from the page, so any key it
# sent would be public; they are open to everyone instead. What keeps them cheap is the
# per-visitor rate limit and the daily AI budget (backend/src/llm/budget.py), not a key.
VISITOR_ROUTE = "/analyze"


def get_valid_api_keys() -> set[str]:
    """
    Get list of valid API keys from environment.

    Supports multiple API keys separated by commas.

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
        if IS_PRODUCTION:
            logger.warning("No API_KEYS configured - only the visitor routes (/analyze) are reachable")
        else:
            logger.warning("No API_KEYS configured - development mode, every route is open")
        return set()
    logger.info(f"Loaded {len(keys)} API key(s) from environment")
    return keys


# Load API keys at module import
VALID_API_KEYS = get_valid_api_keys()


def api_key_slot(provided: Optional[str]) -> Optional[int]:
    """Position (from 1) of the configured key that matches, or None.

    Every key is compared, in constant time, so the response time does not show which
    one matched. The position names a key without exposing anything derived from it.
    """
    if not provided:
        return None
    slot = None
    for i, key in enumerate(sorted(VALID_API_KEYS), start=1):
        if hmac.compare_digest(provided, key):
            slot = i
    return slot


def is_valid_api_key(provided: Optional[str]) -> bool:
    """Compare provided key against valid keys in constant time to prevent timing attacks."""
    return api_key_slot(provided) is not None


def is_visitor_route(path: str) -> bool:
    return path == VISITOR_ROUTE or path.startswith(VISITOR_ROUTE + "/")


def _open_without_key() -> bool:
    """With no keys configured, only a development server runs open. Production fails closed."""
    return not VALID_API_KEYS and not IS_PRODUCTION


async def verify_api_key(api_key: Optional[str] = Security(api_key_header)) -> str:
    """
    Dependency to verify API key from X-API-Key header.

    Raises:
        HTTPException: 401 if API key is missing or invalid
    """
    if _open_without_key():
        return "dev-mode"

    if not api_key:
        security_logger.warning("Authentication failed: No API key provided")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key required. Provide X-API-Key header.",
            headers={"WWW-Authenticate": "ApiKey"},
        )

    if not is_valid_api_key(api_key):
        security_logger.warning("Authentication failed: Invalid API key attempted")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
            headers={"WWW-Authenticate": "ApiKey"},
        )

    return api_key


def _unauthorized(detail: str) -> Response:
    return Response(
        content=f'{{"detail":"{detail}"}}',
        status_code=401,
        media_type="application/json",
        headers={"WWW-Authenticate": "ApiKey"},
    )


class APIKeyAuthMiddleware(BaseHTTPMiddleware):
    """
    Decide who may reach each route.

    - Public endpoints (/, /health, /docs, ...) are open.
    - The visitor routes under /analyze are open without a key (see VISITOR_ROUTE).
    - Every other route needs a valid X-API-Key header.
    - A key that is sent must be valid, on every route. Otherwise a made-up key could
      pick its own rate-limit bucket.

    Origin and Referer headers are never trusted: any script can set them.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        # Let CORS preflight through without auth
        if request.method == "OPTIONS":
            return await call_next(request)
        # The path the router uses. request.url is built from the Host header, which can be forged.
        path = request.scope["path"]
        if path in PUBLIC_ENDPOINTS:
            return await call_next(request)

        client_host = request.client.host if request.client else "unknown"
        api_key = request.headers.get("X-API-Key")

        if api_key:
            if not is_valid_api_key(api_key):
                security_logger.warning(f"Blocked request with invalid API key to {path} from {client_host}")
                return _unauthorized("Invalid API key")
            return await call_next(request)

        if is_visitor_route(path) or _open_without_key():
            return await call_next(request)

        security_logger.warning(f"Blocked unauthenticated request to {path} from {client_host}")
        return _unauthorized("API key required. Provide X-API-Key header.")
