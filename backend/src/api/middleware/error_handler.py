"""
Centralized error handling with consistent response format and request ID.
"""
from __future__ import annotations

import os
import uuid
from typing import Any, Dict

ENV = os.getenv("ENV", "development")
IS_PRODUCTION = ENV == "production"

from fastapi import HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded

from backend.src.llm.exceptions import LLMError


class SessionNotFoundError(Exception):
    """Raised when an analysis session is not found or has expired."""


def get_request_id(request: Request) -> str:
    """Get or create request ID for the current request."""
    if not hasattr(request.state, "request_id"):
        request.state.request_id = str(uuid.uuid4())
    return request.state.request_id


async def request_id_middleware(request: Request, call_next):
    """Set request_id on state for all requests."""
    request.state.request_id = str(uuid.uuid4())
    return await call_next(request)


def error_response(
    request: Request,
    status_code: int,
    code: str,
    message: str,
    details: Dict[str, Any] | None = None,
) -> JSONResponse:
    """Build a consistent error JSON response with request_id."""
    request_id = get_request_id(request)
    body = {
        "error": {
            "code": code,
            "message": message,
            "details": details or {},
            "request_id": request_id,
        }
    }
    return JSONResponse(status_code=status_code, content=body)


async def validation_error_handler(request: Request, exc: RequestValidationError) -> Response:
    """FastAPI/Pydantic request validation error -> 400."""
    errors = exc.errors()
    details = {"validation_errors": errors}
    return error_response(
        request,
        status_code=400,
        code="validation_error",
        message="Invalid input.",
        details=details,
    )


async def session_not_found_handler(request: Request, exc: SessionNotFoundError) -> Response:
    """Session not found -> 404."""
    return error_response(
        request,
        status_code=404,
        code="session_not_found",
        message=str(exc) or "Analysis expired. Start again.",
    )


async def rate_limit_handler(request: Request, exc: RateLimitExceeded) -> Response:
    """Rate limit exceeded -> 429."""
    retry_after = 60
    if hasattr(exc, "detail") and hasattr(exc.detail, "reset_in"):
        try:
            retry_after = int(exc.detail.reset_in)
        except (TypeError, ValueError):
            pass
    resp = error_response(
        request,
        status_code=429,
        code="rate_limit_exceeded",
        message="Too many requests. Wait a moment.",
        details={"retry_after": retry_after},
    )
    resp.headers["Retry-After"] = str(retry_after)
    return resp


async def llm_error_handler(request: Request, exc: LLMError) -> Response:
    """LLM/API unavailable -> 503. In production, do not leak internal error details."""
    details: Dict[str, Any] = {}
    if not IS_PRODUCTION:
        details["detail"] = str(exc)
    return error_response(
        request,
        status_code=503,
        code="llm_unavailable",
        message="AI service unavailable.",
        details=details,
    )


async def http_exception_handler(request: Request, exc: HTTPException) -> Response:
    """Convert HTTPException to consistent format (used for 404 from routes if they keep HTTPException)."""
    code_map = {
        400: "bad_request",
        401: "unauthorized",
        403: "forbidden",
        404: "session_not_found",
        422: "validation_error",
        429: "rate_limit_exceeded",
        500: "server_error",
        503: "service_unavailable",
    }
    code = code_map.get(exc.status_code, "error")
    detail = exc.detail
    if isinstance(detail, dict):
        message = detail.get("message", str(detail))
        details = {k: v for k, v in detail.items() if k != "message"}
    else:
        message = str(detail) if detail else "Request failed."
        details = {}
    return error_response(request, status_code=exc.status_code, code=code, message=message, details=details)


async def generic_exception_handler(request: Request, exc: Exception) -> Response:
    """Any unhandled exception -> 500."""
    from backend.src.utils.logging_config import get_logger
    logger = get_logger(__name__)
    logger.exception("Unhandled exception: %s", exc)
    return error_response(
        request,
        status_code=500,
        code="server_error",
        message="Something went wrong. Try again later.",
        details={},
    )
