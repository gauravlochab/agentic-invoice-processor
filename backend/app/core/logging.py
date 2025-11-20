"""
Structured logging with OTEL support.
"""
import logging
import sys
from typing import Any, Optional
import structlog


def setup_logging(debug: bool = False) -> None:
    """
    Configure application logging with structlog.
    
    Sets up structured logging with JSON output for production
    and console output for development.
    """
    log_level = logging.DEBUG if debug else logging.INFO
    
    # Configure standard logging
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=log_level,
    )
    
    # Configure structlog processors
    shared_processors = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
    ]
    
    if debug:
        # Development: use colored console output
        processors = shared_processors + [
            structlog.dev.ConsoleRenderer()
        ]
    else:
        # Production: use JSON output
        processors = shared_processors + [
            structlog.processors.JSONRenderer()
        ]
    
    structlog.configure(
        processors=processors,
        wrapper_class=structlog.stdlib.BoundLogger,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str) -> structlog.stdlib.BoundLogger:
    """
    Get structlog logger instance with bound context.
    
    Args:
        name: Logger name (usually __name__)
        
    Returns:
        Structured logger instance
    """
    return structlog.get_logger(name)


def bind_invoice_context(
    invoice_id: Optional[str] = None, 
    document_id: Optional[str] = None
) -> None:
    """
    Bind invoice/document IDs to logging context.
    
    This adds the IDs to all subsequent log messages in the current context.
    Useful for tracing all operations related to a specific invoice/document.
    
    Args:
        invoice_id: Invoice ID to bind to context
        document_id: Document ID to bind to context
    """
    ctx = {}
    if invoice_id:
        ctx["invoice_id"] = invoice_id
    if document_id:
        ctx["document_id"] = document_id
    
    if ctx:
        structlog.contextvars.bind_contextvars(**ctx)
