"""Alembic's entry point. It uses Rudcon's own engine, so it migrates the database the app
is about to open, unless rudcon.db hands it another connection."""

from __future__ import annotations

from alembic import context

from rudcon.db import get_engine, managed_by_migrations
from rudcon.tables import Base

if context.is_offline_mode():
    raise SystemExit("Rudcon's migrations run against the database, not as SQL scripts.")


def _run(connection) -> None:
    # render_as_batch: SQLite cannot alter most things in place, so Alembic rebuilds tables.
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        render_as_batch=True,
        include_name=managed_by_migrations,
    )
    with context.begin_transaction():
        context.run_migrations()


# A connection handed in (the Author's own database while Demo mode is on), or the
# database the app is about to open.
given = context.config.attributes.get("connection")
if given is not None:
    _run(given)
else:
    with get_engine().connect() as connection:
        _run(connection)
