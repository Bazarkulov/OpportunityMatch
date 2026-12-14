"""PostgreSQL connection, sessions and schema creation."""
from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine, text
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


# Columns added to tables that already exist in deployed databases. `create_all` only creates missing
# tables, never missing columns, so these run after it on every start. Each one must be safe to repeat.
MIGRATIONS = (
    # v3.1: exams can belong to a course
    "ALTER TABLE exams ADD COLUMN IF NOT EXISTS course_id UUID REFERENCES courses (id) ON DELETE SET NULL",
    "CREATE INDEX IF NOT EXISTS ix_exams_course_id ON exams (course_id)",
    # v3.2: adaptive planner controls; defaults preserve existing rows.
    "ALTER TABLE exams ADD COLUMN IF NOT EXISTS importance INTEGER NOT NULL DEFAULT 3",
    "ALTER TABLE study_settings ADD COLUMN IF NOT EXISTS daily_limit INTEGER NOT NULL DEFAULT 6",
    "ALTER TABLE study_settings ADD COLUMN IF NOT EXISTS break_minutes INTEGER NOT NULL DEFAULT 10",
)


def create_tables() -> None:
    """Create any missing tables, then apply MIGRATIONS. Existing data is left untouched."""
    from backend import models  # noqa: F401  (registers the tables on Base.metadata)
    Base.metadata.create_all(bind=engine)
    with engine.begin() as connection:
        for statement in MIGRATIONS:
            connection.execute(text(statement))


def drop_tables() -> None:
    from backend import models  # noqa: F401
    Base.metadata.drop_all(bind=engine)
