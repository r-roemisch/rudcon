"""The database is shaped only by migrations, and the migrations match the tables."""

from __future__ import annotations

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import inspect, select

from rudcon import db
from rudcon.tables import Base, Subject

TABLES = {
    "setting", "model_call", "subject", "document", "passage", "passage_fts", "idea", "idea_link",
    "core_text", "piece", "connection", "channel_snapshot", "channel_day", "piece_numbers",
    "verdict", "chat_message", "council_round", "suggestion_run", "suggestion",
    "feedback", "lesson",
}  # fmt: skip


def _table_names() -> set[str]:
    return set(inspect(db.get_engine()).get_table_names())


def test_a_new_database_gets_every_table_from_the_migrations():
    db.migrate()
    assert TABLES | {"alembic_version"} <= _table_names()


def test_the_migrations_create_exactly_what_the_tables_describe():
    db.migrate()
    with db.get_engine().connect() as connection:
        context = MigrationContext.configure(
            connection, opts={"include_name": db.managed_by_migrations}
        )
        differences = compare_metadata(context, Base.metadata)
    assert differences == []


def test_the_authors_three_subjects_exist_from_the_first_start():
    db.migrate()
    with db.session_scope() as session:
        names = list(session.scalars(select(Subject.name).order_by(Subject.id)))
        descriptions = list(session.scalars(select(Subject.description)))
    assert names == ["AI implementation for non-technical people", "AI security", "AI development"]
    assert all(descriptions)


def test_migrating_twice_changes_nothing():
    db.migrate()
    db.migrate()
    assert TABLES <= _table_names()
    with db.session_scope() as session:
        assert len(list(session.scalars(select(Subject)))) == 3


def test_the_migrations_can_be_undone_and_redone():
    db.migrate()
    db.downgrade("base")
    assert not (TABLES & _table_names())
    db.migrate()
    assert TABLES <= _table_names()


def test_the_database_lives_in_the_data_directory(isolated):
    db.migrate()
    assert (isolated / "data" / "rudcon.db").is_file()
