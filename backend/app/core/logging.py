"""
Structured logging with OTEL support and request tracing.
"""
import logging
import sys
import uuid
from typing import Any, Optional
import structlog


def setup_logging(debug: bool = False) -> None:
    """
    Configure application logging with structlog.
    
    Sets up structured logging with:
    - Request ID propagation for tracing
    - Module-level log filtering
    - Enhanced visual formatting for development
    - JSON output for production
    """
    log_level = logging.DEBUG if debug else logging.INFO
    
    # Configure standard logging
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=log_level,
    )
    
    # Configure module-level log filters to reduce noise
    _configure_module_log_levels(debug)
    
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
        # Development: use enhanced colored console output
        processors = shared_processors + [
            _add_log_icons,
            structlog.dev.ConsoleRenderer(colors=True)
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


def _configure_module_log_levels(debug: bool) -> None:
    """
    Configure log levels for different modules to reduce noise.
    
    Strategy:
    - App code: INFO (or DEBUG if debug=True)
    - SQLAlchemy: WARNING (errors + slow queries only)
    - LangChain/OpenAI: ERROR (silence verbose output)
    - HTTP clients: WARNING (important events only)
    - PDF libraries: ERROR (suppress verbose parsing output)
    """
    # Third-party library log levels
    noisy_loggers = {
        "sqlalchemy.engine": logging.WARNING,
        "sqlalchemy.pool": logging.WARNING,
        "sqlalchemy.dialects": logging.WARNING,
        "sqlalchemy.orm": logging.WARNING,
        "langchain": logging.ERROR,
        "langchain_core": logging.ERROR,
        "langchain_openai": logging.ERROR,
        "langgraph": logging.ERROR,
        "openai": logging.ERROR,
        "httpx": logging.WARNING,
        "httpcore": logging.WARNING,
        "urllib3": logging.WARNING,
        # PDF parsing libraries - suppress verbose debug output
        "pdfminer": logging.ERROR,
        "pdfminer.pdfparser": logging.ERROR,
        "pdfminer.pdfdocument": logging.ERROR,
        "pdfminer.pdfpage": logging.ERROR,
        "pdfminer.pdfinterp": logging.ERROR,
        "pdfminer.converter": logging.ERROR,
        "pdfminer.cmapdb": logging.ERROR,
        "pdfminer.psparser": logging.ERROR,
        "pdfplumber": logging.ERROR,
    }
    
    for logger_name, level in noisy_loggers.items():
        logging.getLogger(logger_name).setLevel(level)
    
    # Disable pdfminer's debug mode which uses print() statements
    _disable_pdfminer_debug()


def _disable_pdfminer_debug() -> None:
    """
    Disable pdfminer's debug mode which outputs directly to stdout.
    
    pdfminer uses print() statements for debug output, not the logging module.
    This disables the STRICT mode and debug settings.
    """
    try:
        import pdfminer.settings
        pdfminer.settings.STRICT = False
    except (ImportError, AttributeError):
        pass
    
    try:
        import pdfminer.pdfparser
        pdfminer.pdfparser.STRICT = False
    except (ImportError, AttributeError):
        pass
    
    try:
        import pdfminer.psparser
        # PSStackParser has a debug attribute that controls print statements
        pdfminer.psparser.PSStackParser.debug = 0
        pdfminer.psparser.STRICT = False
    except (ImportError, AttributeError):
        pass
    
    try:
        import pdfminer.pdfinterp
        pdfminer.pdfinterp.STRICT = False
    except (ImportError, AttributeError):
        pass


def _add_log_icons(logger: Any, method_name: str, event_dict: dict) -> dict:
    """
    Add visual icons to log messages based on level and context.
    Makes logs more scannable in development mode.
    """
    level = event_dict.get("level", "").upper()
    event = event_dict.get("event", "")
    
    # Add icons based on log level
    icons = {
        "DEBUG": "🔍",
        "INFO": "ℹ️",
        "WARNING": "⚠️",
        "ERROR": "❌",
        "CRITICAL": "🔥",
    }
    
    # Add context-specific icons for common operations
    if "query" in event.lower() or "sql" in event.lower():
        if level == "ERROR":
            event_dict["icon"] = "❌"
        elif "slow" in event.lower():
            event_dict["icon"] = "⚡"
        else:
            event_dict["icon"] = "✅"
    elif "upload" in event.lower():
        event_dict["icon"] = "📤"
    elif "download" in event.lower():
        event_dict["icon"] = "📥"
    elif "extract" in event.lower():
        event_dict["icon"] = "📄"
    elif level in icons and "icon" not in event_dict:
        event_dict["icon"] = icons[level]
    
    return event_dict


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
