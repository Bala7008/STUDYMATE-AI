"""Database connection, session management, and explicit dialect tracking."""

import logging
from typing import Generator
from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from app.config import get_settings

logger = logging.getLogger("studymate.db")
settings = get_settings()

Base = declarative_base()

_active_dialect = "mysql"
_active_db_label = settings.MYSQL_DATABASE
_fallback_reason = ""


def _build_engine():
    global _active_dialect, _active_db_label, _fallback_reason
    url = settings.DATABASE_URL

    if url.startswith("sqlite"):
        _active_dialect = "sqlite"
        _active_db_label = url
        return create_engine(url, connect_args={"check_same_thread": False}, future=True)

    mysql_engine = create_engine(
        url,
        pool_pre_ping=True,
        pool_recycle=1800,
        pool_size=10,
        max_overflow=20,
        future=True,
    )
    try:
        with mysql_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        _active_dialect = "mysql"
        _active_db_label = f"{settings.MYSQL_HOST}:{settings.MYSQL_PORT}/{settings.MYSQL_DATABASE}"
        logger.info("Connected to MySQL database at %s", _active_db_label)
        return mysql_engine
    except Exception as exc:
        if settings.ALLOW_SQLITE_FALLBACK:
            _active_dialect = "sqlite"
            _active_db_label = settings.SQLITE_FALLBACK_PATH
            _fallback_reason = f"MySQL unreachable ({exc.__class__.__name__}); using explicit SQLite fallback."
            logger.warning(_fallback_reason)
            return create_engine(
                f"sqlite:///{settings.SQLITE_FALLBACK_PATH}",
                connect_args={"check_same_thread": False},
                future=True,
            )
        logger.error("Failed to connect to MySQL: %s", exc)
        # Return engine anyway so startup errors report clearly on health check / first query
        _active_dialect = "mysql (disconnected)"
        _fallback_reason = str(exc)
        return mysql_engine


engine = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_db_status() -> dict:
    connected = False
    error = _fallback_reason
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        connected = True
    except Exception as exc:
        connected = False
        error = str(exc)
    return {
        "dialect": _active_dialect,
        "target": _active_db_label,
        "connected": connected,
        "fallback_active": bool(_fallback_reason and _active_dialect == "sqlite"),
        "note": error if error else "Healthy",
    }
