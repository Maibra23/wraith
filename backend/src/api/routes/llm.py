"""
API routes for direct LLM chat (e.g. E2E diagnostic audits).
"""

import json
import os
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from backend.src.api.middleware import limiter
from backend.src.llm import get_initialized_provider

router = APIRouter(prefix="/llm", tags=["LLM"])

ENV = os.getenv("ENV", "development")


class ChatMessage(BaseModel):
    role: str = Field(..., description="role: user, system, or assistant")
    content: str = Field(..., description="message content")


class ResponseFormat(BaseModel):
    type: str = Field(default="text", description="text or json_object")


class LlmChatRequest(BaseModel):
    messages: List[ChatMessage] = Field(..., description="chat messages")
    temperature: Optional[float] = Field(default=0.1, ge=0.0, le=2.0)
    response_format: Optional[ResponseFormat] = Field(default=None)


@router.post("/chat")
@limiter.limit("5/minute")
async def llm_chat(
    request: Request,
    response: Response,
    llm_request: LlmChatRequest,
) -> Dict[str, Any]:
    """
    Single completion using the configured language model.
    Used by E2E diagnostic harness for audit prompts.
    Returns { "content": "<string>" } for compatibility with OpenAI-style clients.
    Never available in production: it forwards any system prompt to the paid models,
    so with one flag switched on it was an open AI proxy. Run the harness locally.
    """
    if ENV == "production":
        raise HTTPException(
            status_code=403,
            detail="Endpoint disabled in production.",
        )
    provider = await get_initialized_provider()
    if not provider.is_loaded:
        raise HTTPException(status_code=503, detail="LLM not loaded")

    system_prompt: Optional[str] = None
    parts: List[str] = []
    for msg in llm_request.messages:
        if msg.role == "system":
            system_prompt = msg.content
        else:
            parts.append(msg.content)
    prompt = "\n\n".join(parts) if parts else ""
    if not prompt:
        raise HTTPException(status_code=400, detail="No user or assistant content in messages")

    want_json = (
        llm_request.response_format is not None
        and getattr(llm_request.response_format, "type", "") == "json_object"
    )
    if want_json:
        prompt = (
            prompt
            + "\n\nYou MUST respond with ONLY valid JSON. No thinking, no markdown, no text before or after. Start with {."
        )

    try:
        result = await provider.complete(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=llm_request.temperature or 0.1,
            max_tokens=4096,
        )
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))

    if want_json and result:
        parsed = provider._extract_json(result)
        if parsed is not None:
            result = json.dumps(parsed)

    return {"content": result or "{}"}
