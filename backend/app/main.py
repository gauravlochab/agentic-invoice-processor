"""
FastAPI application entry point.
"""
from contextlib import asynccontextmanager
import uuid
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
import structlog

from app.core.config import settings
from app.core.logging import setup_logging, get_logger
# ✅ FIXED: Chat agent now uses custom LangGraph implementation (no broken imports)
# See upgrades/CUSTOM_CHAT_AGENT_SOLUTION.md for details
from app.api.v1.routers import health, invoices, queue, contracts, analytics, auth, chat
from app.services.metrics.prometheus import get_metrics, get_metrics_content_type

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for startup and shutdown events.
    """
    # Startup
    setup_logging(debug=settings.debug)
    logger.info("starting_application", service="invoice-agent-api", version="0.1.0")
    yield
    # Shutdown
    logger.info("shutting_down_application")


app = FastAPI(
    title="Invoice Agent API",
    version="0.1.0",
    description="Agentic Invoice Processing System with Human-in-the-Loop Review",
    lifespan=lifespan
)

# Request ID Middleware for tracing
class RequestIDMiddleware(BaseHTTPMiddleware):
    """
    Middleware to add unique request ID to each request.
    The request ID is bound to the logging context for tracing.
    """
    async def dispatch(self, request: Request, call_next):
        # Generate or extract request ID
        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4())[:8])
        
        # Bind to logging context for all subsequent logs
        structlog.contextvars.bind_contextvars(request_id=request_id)
        
        # Process request
        response = await call_next(request)
        
        # Add request ID to response headers
        response.headers["X-Request-ID"] = request_id
        
        # Clear context after request
        structlog.contextvars.clear_contextvars()
        
        return response

# Add request ID middleware first (before CORS)
app.add_middleware(RequestIDMiddleware)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # TODO: Configure from settings for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount routers
app.include_router(auth.router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(health.router, prefix="/api/v1", tags=["health"])
app.include_router(invoices.router, prefix="/api/v1/invoices", tags=["invoices"])
app.include_router(queue.router, prefix="/api/v1/queue", tags=["queue"])
app.include_router(contracts.router, prefix="/api/v1/contracts", tags=["contracts"])
app.include_router(analytics.router, prefix="/api/v1/analytics", tags=["analytics"])
# ✅ FIXED: Chat router re-enabled with custom agent implementation
app.include_router(chat.router, prefix="/api/v1/chat", tags=["chat"])

# Root health check (for backward compatibility)
@app.get("/health")
async def root_health():
    """Root health check endpoint."""
    return {"status": "ok", "service": "invoice-agent-api"}


# Prometheus metrics endpoint
@app.get("/metrics")
async def metrics():
    """
    Prometheus metrics endpoint.
    
    Returns metrics in Prometheus exposition format for scraping.
    """
    from fastapi.responses import Response
    return Response(
        content=get_metrics(),
        media_type=get_metrics_content_type()
    )
