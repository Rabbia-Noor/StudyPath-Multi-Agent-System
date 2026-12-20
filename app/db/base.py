"""SQLAlchemy engine / session / declarative base."""
from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    pass


def _column_default_sql(column) -> str | None:
    """SQL literal for a column's simple scalar default (None if there is none)."""
    default = column.default
    if default is None or not getattr(default, "is_scalar", False):
        return None
    value = default.arg
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, str):
        return "'" + value.replace("'", "''") + "'"
    return None


def _make_engine(url: str):
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}

    # Make sure the parent directory exists before SQLite tries to create the file.
    # (A fresh clone on Windows has no data/ folder -> sqlite3.OperationalError.)
    if url.startswith("sqlite") and ":memory:" not in url:
        db_path = url.replace("sqlite:///", "", 1)
        if db_path:
            Path(db_path).expanduser().parent.mkdir(parents=True, exist_ok=True)

    engine = create_engine(url, connect_args=connect_args, future=True, pool_pre_ping=True)

    if url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _sqlite_pragmas(dbapi_conn, _rec):  # pragma: no cover
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA journal_mode=WAL")
            cur.close()

    return engine


engine = _make_engine(settings.db_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    """Transactional scope for scripts / agents / MCP tools."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def init_db() -> None:
    """Create all tables, then add any column the models gained since.

    The project has no Alembic migrations, so `create_all` alone would leave an
    existing database missing new columns (it never alters a table). Two idempotent
    statements per gap: add the column, backfill a default if the model has one.
    """
    from sqlalchemy import inspect, text

    from app.db import models  # noqa: F401

    Base.metadata.create_all(bind=engine)

    inspector = inspect(engine)
    with engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            if not inspector.has_table(table.name):
                continue
            present = {col["name"] for col in inspector.get_columns(table.name)}
            for column in table.columns:
                if column.name in present:
                    continue
                ddl = f"ALTER TABLE {table.name} ADD COLUMN {column.name} "
                ddl += str(column.type.compile(dialect=engine.dialect))
                default = _column_default_sql(column)
                if default is not None:
                    ddl += f" DEFAULT {default}"
                conn.execute(text(ddl))
