"""
Analytics Middleware for FastAPI.

Extracts analytics headers and provides request context.
"""

import uuid
from typing import Optional, Tuple
from fastapi import Request


def extract_analytics_headers(request: Request) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """
    Extract analytics identifiers from request headers.

    Returns:
        Tuple of (user_id, client_session_id, request_id)
    """
    user_id = request.headers.get("x-user-id")
    client_session_id = request.headers.get("x-client-session-id")
    request_id = request.headers.get("x-request-id")

    # Generate request_id if not provided
    if not request_id:
        request_id = str(uuid.uuid4())

    return user_id, client_session_id, request_id


def get_client_info(request: Request) -> dict:
    """
    Extract client information from request for analytics.

    Returns:
        Dictionary with client info (country_code if available from CDN headers)
    """
    return {
        "country_code": (
            request.headers.get("cf-ipcountry") or
            request.headers.get("x-vercel-ip-country") or
            None
        ),
        "user_agent": request.headers.get("user-agent"),
    }
