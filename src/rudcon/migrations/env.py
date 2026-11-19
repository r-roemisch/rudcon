"""Alembic's entry point. It uses Rudcon's own engine, so it always migrates the database
the app is about to open."""

from __future__ import annotations

from alembic import context

from rudcon.db import get_engine, managed_by_migrations
from rudcon.tables import Base

if context.is_offline_mode():
    raise SystemExit("Rudcon's migrations run against the database, not as SQL scripts.")

with get_engine().connect() as connection:
    # render_as_batch: SQLite cannot alter most things in place, so Alembic rebuilds tables.
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        render_as_batch=True,
        include_name=managed_by_migrations,
    )
    with context.begin_transaction():
        context.run_migrations()
