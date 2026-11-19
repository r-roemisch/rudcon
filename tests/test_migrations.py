"""The database is shaped only by migrations, and the migrations match the tables."""

from __future__ import annotations

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import inspect

from rudcon import db
from rudcon.tables import Base


def _table_names() -> set[str]:
    return set(inspect(db.get_engine()).get_table_names())


def test_a_new_database_gets_every_table_from_the_migrations():
    db.migrate()
    assert {"setting", "model_call", "alembic_version"} <= _table_names()


def test_the_migrations_create_exactly_what_the_tables_describe():
    db.migrate()
    with db.get_engine().connect() as connection:
        differences = compare_metadata(MigrationContext.configure(connection), Base.metadata)
    assert differences == []


def test_migrating_twice_changes_nothing():
    db.migrate()
    db.migrate()
    assert {"setting", "model_call"} <= _table_names()


def test_the_migrations_can_be_undone_and_redone():
    db.migrate()
    db.downgrade("base")
    assert not ({"setting", "model_call"} & _table_names())
    db.migrate()
    assert {"setting", "model_call"} <= _table_names()


def test_the_database_lives_in_the_data_directory(isolated):
    db.migrate()
    assert (isolated / "data" / "rudcon.db").is_file()
