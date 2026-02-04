"""
Main FastAPI application entry point.

Configures the API, includes routers, and handles startup/shutdown events.
"""

import os
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from backend.src.api.dependencies import get_llm_client, get_session_store
from backend.src.api.routes.analyze import router as analyze_router
from backend.src.models.responses import HealthResponse

app = FastAPI(
    title="Wraith API",
    version="1.0.0",
    description="Game Theory Analysis API",
)

# Configure CORS
origins = [
    "http://localhost:3000",  # Frontend development server
    os.getenv("FRONTEND_URL", ""), # Frontend production URL
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=[str(origin) for origin in origins if origin],  # Allow specific origins
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)

# Include API routers
app.include_router(analyze_router)

@app.on_event("startup")
async def startup_event():
    """Application startup event: verify LLM connection."""
    print("API startup: Verifying LLM connection...")
    llm_client = get_llm_client()
    try:
        if not await llm_client.health_check():
            print("WARNING: LLM client health check failed at startup.")
    except Exception as e:
        print(f"ERROR: LLM client health check raised an exception: {e}")
    print("API startup complete.")
    app.state.start_time = time.time()

@app.on_event("shutdown")
async def shutdown_event():
    """Application shutdown event: cleanup sessions."""
    print("API shutdown: Cleaning up expired sessions...")
    session_store = get_session_store()
    deleted_count = session_store.cleanup_expired()
    print(f"API shutdown: Removed {deleted_count} expired sessions.")
    print("API shutdown complete.")


@app.get("/health", response_model=HealthResponse, summary="Health Check")
async def health_check(request: Request) -> HealthResponse:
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
