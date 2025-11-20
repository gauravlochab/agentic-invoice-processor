"""
SQLAlchemy base configuration.
"""
from typing import Generator
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session

from app.core.config import settings

# Create engine with database_url from settings
engine = create_engine(
    settings.database_url, 
    pool_pre_ping=True,
    echo=settings.debug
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
