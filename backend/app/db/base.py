"""
SQLAlchemy base configuration with smart query logging.
"""
from typing import Generator
import time
from sqlalchemy import create_engine, event
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.engine import Engine

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# Create engine with database_url from settings
engine = create_engine(
    settings.database_url, 
    pool_pre_ping=True,
    echo=False  # Disable verbose echo, use custom event listener
)

# Smart query logging - only log summaries with timing
@event.listens_for(Engine, "before_cursor_execute")
def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
    """Record query start time."""
    conn.info.setdefault("query_start_time", []).append(time.time())


@event.listens_for(Engine, "after_cursor_execute")
def after_cursor_execute(conn, cursor, statement, parameters, context, executemany):
    """Log query summary with execution time."""
    total_time = time.time() - conn.info["query_start_time"].pop()
    duration_ms = round(total_time * 1000, 1)
    
    # Extract query type (SELECT, INSERT, UPDATE, DELETE, etc.)
    query_type = statement.strip().split()[0].upper() if statement else "UNKNOWN"
    
    # Extract table name from query (simplified)
    table_name = "unknown"
    if "FROM" in statement.upper():
        try:
            table_name = statement.upper().split("FROM")[1].strip().split()[0].lower()
        except:
            pass
    elif "INTO" in statement.upper():
        try:
            table_name = statement.upper().split("INTO")[1].strip().split()[0].lower()
        except:
            pass
    elif "UPDATE" in statement.upper():
        try:
            table_name = statement.upper().split("UPDATE")[1].strip().split()[0].lower()
        except:
            pass
    
    # Check if query is cached
    is_cached = context.compiled_cache is not None if hasattr(context, 'compiled_cache') else False
    
    # Determine log level based on query performance
    slow_query_threshold = 500  # ms
    
    if duration_ms > slow_query_threshold:
        # Slow query - log as warning with full details
        logger.warning(
            "slow_query_detected",
            query_type=query_type,
            table=table_name,
            duration_ms=duration_ms,
            cached=is_cached,
            statement=statement[:200] + "..." if len(statement) > 200 else statement
        )
    elif settings.debug:
        # Development mode - log all queries at info level
        logger.info(
            "query_executed",
            query_type=query_type,
            table=table_name,
            duration_ms=duration_ms,
            cached=is_cached
        )
    # In production (not debug), only slow queries and errors are logged


@event.listens_for(Engine, "handle_error")
def handle_error(exception_context):
    """Log database errors with full context."""
    logger.error(
        "database_error",
        error=str(exception_context.original_exception),
        statement=exception_context.statement[:500] if exception_context.statement else None,
        parameters=str(exception_context.parameters)[:200] if exception_context.parameters else None
    )

# Create SessionLocal factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class for ORM models
Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    """
    Dependency to get database session.
    Yields session and ensures cleanup in finally block.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
