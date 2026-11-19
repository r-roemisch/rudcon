"""The database: one SQLite file in the data directory, changed only by migrations."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from rudcon.config import get_settings

MIGRATIONS = Path(__file__).parent / "migrations"

# The word index and the meaning index are SQLite virtual tables with shadow tables of their
# own. They are made by migration and code, not described in rudcon.tables, so comparing
# the tables with the migrations leaves them out.
UNMANAGED_TABLES = ("passage_fts", "passage_vec")

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None
# Whether the vector extension (sqlite-vec) could be loaded. Without it, search works by
# words only.
_vec_loaded: bool | None = None

log = logging.getLogger("rudcon.db")


def managed_by_migrations(name: str | None, type_: str, _parent_names) -> bool:
    """For Alembic: whether a table is described in rudcon.tables."""
    return not (type_ == "table" and name is not None and name.startswith(UNMANAGED_TABLES))


def _load_vec(dbapi_connection) -> None:
    global _vec_loaded
    try:
        import sqlite_vec

        dbapi_connection.enable_load_extension(True)
        sqlite_vec.load(dbapi_connection)
        dbapi_connection.enable_load_extension(False)
        _vec_loaded = True
    except Exception as exc:  # a Python built without extension loading, or no wheel
        if _vec_loaded is None:
            log.warning("search by meaning is off: sqlite-vec did not load (%s)", exc)
        _vec_loaded = False


def _on_connect(dbapi_connection, _record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.close()
    _load_vec(dbapi_connection)


def vec_available() -> bool:
    """Whether vectors can be stored and searched in this database."""
    if _vec_loaded is None:
        with get_engine().connect():
            pass  # opening a connection decides it
    return bool(_vec_loaded)


def get_engine() -> Engine:
    global _engine, _session_factory
    if _engine is None:
        path = get_settings().db_path
        path.parent.mkdir(parents=True, exist_ok=True)
        engine = create_engine(
            f"sqlite:///{path.as_posix()}", connect_args={"check_same_thread": False}
        )
        event.listen(engine, "connect", _on_connect)
        _engine = engine
        _session_factory = sessionmaker(engine, expire_on_commit=False)
    return _engine


def reset() -> None:
    """Close the database, so the next use opens it from the settings again. For tests."""
    global _engine, _session_factory, _vec_loaded
    if _engine is not None:
        _engine.dispose()
    _engine, _session_factory, _vec_loaded = None, None, None


@contextmanager
def session_scope() -> Iterator[Session]:
    """One transaction: committed when the block ends, rolled back when it raises."""
    get_engine()
    assert _session_factory is not None
    session = _session_factory()
    try:
        yield session
        session.commit()
    except BaseException:
        session.rollback()
        raise
    finally:
        session.close()


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one transaction per request."""
    with session_scope() as session:
        yield session


# The database for an API route. scope="function" commits when the route's function ends,
# before its answer is sent. FastAPI's default ("request") commits after the answer, and a
# request sent the moment that answer arrives could then read the database as it was
# before the change: a reload would show the old state, and two quick saves would clash.
Database = Annotated[Session, Depends(get_db, scope="function")]


def _alembic_config():
    from alembic.config import Config

    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS))
    return config


def migrate() -> None:
    """Bring the database to the newest shape. Safe to run on every start."""
    from alembic import command

    command.upgrade(_alembic_config(), "head")


def downgrade(revision: str) -> None:
    """Take the database back to an older shape. For tests of the migrations."""
    from alembic import command

    command.downgrade(_alembic_config(), revision)
