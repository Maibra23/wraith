"""Rate limiting configuration using slowapi."""

import os
from slowapi import Limiter
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from fastapi import Request, Response
from fastapi.responses import JSONResponse

from ...utils.logging_config import get_logger, get_security_logger

logger = get_logger(__name__)
security_logger = get_security_logger()


def get_api_key_or_ip(request: Request) -> str:
    """
    Get identifier for rate limiting - prefer API key, fallback to IP.

    This allows:
    - Different rate limits per API key
    - IP-based rate limiting when no API key is provided
    - Better tracking of usage per client

    Args:
        request: FastAPI request object

    Returns:
        API key (if present) or IP address
    """
    # Try to get API key from header
    api_key = request.headers.get("X-API-Key")

    if api_key:
        # Rate limit by API key (truncated for logging)
        return f"key:{api_key[:16]}"

    # Fall back to IP address
    return get_remote_address(request)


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
        RATE_LIMIT_STORAGE: Storage backend (default: "memory://")
                           For production: "redis://localhost:6379"

    Examples:
        RATE_LIMIT_DEFAULT="100/minute"
        RATE_LIMIT_ANALYZE="10/minute"
        RATE_LIMIT_HEALTH="60/minute"
        RATE_LIMIT_STORAGE="redis://localhost:6379"
    """
    return {
        "default": os.getenv("RATE_LIMIT_DEFAULT", "100/minute"),
        "analyze": os.getenv("RATE_LIMIT_ANALYZE", "10/minute"),
        "health": os.getenv("RATE_LIMIT_HEALTH", "60/minute"),
    }
