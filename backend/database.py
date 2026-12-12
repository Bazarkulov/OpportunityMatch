"""PostgreSQL connection, sessions and schema creation."""
from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.config import get_settings

engine = create_engine(get_settings().database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one database session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_tables() -> None:
    """Create any missing tables. Existing tables are left untouched."""
    from backend import models  # noqa: F401  (registers the tables on Base.metadata)
    Base.metadata.create_all(bind=engine)


def drop_tables() -> None:
    from backend import models  # noqa: F401
    Base.metadata.drop_all(bind=engine)
