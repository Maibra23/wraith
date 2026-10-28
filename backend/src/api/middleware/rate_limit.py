"""Rate limiting configuration using slowapi."""

import hashlib
import os
from slowapi import Limiter
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from fastapi import Request, Response
from fastapi.responses import JSONResponse

from ...utils.logging_config import get_logger, get_security_logger
from .auth import is_valid_api_key

logger = get_logger(__name__)
security_logger = get_security_logger()


def client_ip(request: Request) -> str:
    """
    The visitor's own address.

    On Fly.io every connection arrives from Fly's proxy, so request.client is the same
    address for all visitors. Fly's edge sets Fly-Client-IP to the real one. The header is
    only read when running on Fly (FLY_APP_NAME is set by Fly), where the edge supplies
    it; anywhere else a client could forge it.
    """
    if os.getenv("FLY_APP_NAME"):
        fly_ip = request.headers.get("fly-client-ip", "").strip()
        if fly_ip:
            return fly_ip
    return get_remote_address(request)


def get_api_key_or_ip(request: Request) -> str:
    """
    Identifier for rate limiting: a valid API key, otherwise the visitor's IP.

    Only a key that passes validation gets its own bucket. A made-up key falls back to
    the IP, so sending a new random key on each request does not reset the limit.
    """
    api_key = request.headers.get("X-API-Key")
    if is_valid_api_key(api_key):
        return "key:" + hashlib.sha256(api_key.encode()).hexdigest()[:16]
    return "ip:" + client_ip(request)


# Create limiter instance
limiter = Limiter(
    key_func=get_api_key_or_ip,
    default_limits=[os.getenv("RATE_LIMIT_DEFAULT", "100/minute")],
    storage_uri=os.getenv("RATE_LIMIT_STORAGE", "memory://"),
    headers_enabled=True,  # Add rate limit headers to responses
)


async def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded) -> Response:
    """
    Custom handler for rate limit exceeded errors.

    Logs the violation and returns a JSON response with retry information.

    Args:
        request: The request that exceeded the rate limit
        exc: The RateLimitExceeded exception

    Returns:
        JSON response with 429 status code
    """
    identifier = get_api_key_or_ip(request)

    security_logger.warning(
        f"Rate limit exceeded for {identifier} on {request.url.path} - {exc.detail}"
    )

    return JSONResponse(
        status_code=429,
        content={
            "detail": "Rate limit exceeded. Please try again later.",
            "limit": str(exc.detail),
            "retry_after": request.state.view_rate_limit.reset_in if hasattr(request.state, 'view_rate_limit') else None,
        },
        headers={
            "Retry-After": str(exc.detail.reset_in) if hasattr(exc.detail, 'reset_in') else "60",
        },
    )


def get_rate_limits() -> dict[str, str]:
    """
    Get rate limit configuration from environment variables.

    Returns:
        Dictionary of endpoint patterns to rate limits

    Environment Variables:
        RATE_LIMIT_DEFAULT: Default rate limit (default: "100/minute")
        RATE_LIMIT_ANALYZE: Rate limit for /analyze endpoints (default: "10/minute")
        RATE_LIMIT_HEALTH: Rate limit for /health endpoint (default: "60/minute")
        RATE_LIMIT_STORAGE: Storage backend (default: "memory://", in-memory only)

    Examples:
        RATE_LIMIT_DEFAULT="100/minute"
        RATE_LIMIT_ANALYZE="10/minute"
        RATE_LIMIT_HEALTH="60/minute"
        RATE_LIMIT_STORAGE="memory://"
    """
    return {
        "default": os.getenv("RATE_LIMIT_DEFAULT", "100/minute"),
        "analyze": os.getenv("RATE_LIMIT_ANALYZE", "10/minute"),
        "health": os.getenv("RATE_LIMIT_HEALTH", "60/minute"),
    }
