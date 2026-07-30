"""
SQLAlchemy database engine and session management.

Uses SQLite for the MVP; the DATABASE_URL setting can be swapped
to PostgreSQL for production without code changes.
"""

from __future__ import annotations

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from macrointel.config import get_settings


def _get_engine():
    """Create the SQLAlchemy engine from settings."""
    settings = get_settings()
    connect_args = {}

    # SQLite-specific: enable WAL mode and foreign keys
    if settings.DATABASE_URL.startswith("sqlite"):
        connect_args["check_same_thread"] = False

    engine = create_engine(
        settings.DATABASE_URL,
        connect_args=connect_args,
        echo=settings.DEBUG,
    )

    # Enable WAL mode for SQLite (better concurrent read performance)
    if settings.DATABASE_URL.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_conn, _connection_record):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


engine = _get_engine()
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


def get_db() -> Session:
    """FastAPI dependency: yield a database session, auto-close on exit."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
