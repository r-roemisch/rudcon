"""The database is shaped only by migrations, and the migrations match the tables."""

from __future__ import annotations

import json

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import inspect, select, text

from rudcon import db
from rudcon.tables import Base, Idea, Piece, PieceVersion, Subject, utcnow

TABLES = {
    "setting", "model_call", "subject", "document", "passage", "passage_fts", "idea", "idea_link",
    "core_text", "piece", "piece_version", "connection", "channel_snapshot", "channel_day",
    "piece_numbers", "verdict", "chat_message", "council_round", "suggestion_run", "suggestion",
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


def test_the_one_version_kept_before_becomes_one_of_every_version_kept():
    """Before 0019 a Piece kept one other version beside its draft; since, it keeps every
    version. Each way, nothing shown or kept is lost."""
    db.migrate()

    def version(number: int, words: str) -> dict:
        return {"number": number, "fields": json.dumps({"text": words}), "made_by": "model"}

    with db.session_scope() as session:
        idea = Idea(title="Kept versions")
        session.add(idea)
        session.flush()
        # One shows its redraft, the other the version from before it, brought back.
        for shown in (2, 1):
            piece = Piece(idea_id=idea.id, channel="x", format="x_post", drafted_by="m",
                          drafted_at=utcnow(), version=shown,
                          fields=json.dumps({"text": ["First", "Redraft"][shown - 1]}))  # fmt: skip
            session.add(piece)
            session.flush()
            session.add_all(
                PieceVersion(piece_id=piece.id, **version(n, words))
                for n, words in ((1, "First"), (2, "Redraft"))
            )

    db.downgrade("0018")
    with db.get_engine().connect() as connection:
        kept = [json.loads(v) for (v,) in connection.execute(
            text("SELECT other_version FROM piece ORDER BY id"))]  # fmt: skip
    assert kept == [
        {"fields": {"text": "First"}, "is": "before_redraft"},
        {"fields": {"text": "Redraft"}, "is": "redraft"},
    ]

    db.migrate()
    with db.session_scope() as session:
        found = session.scalars(select(Piece).order_by(Piece.id)).all()
        for piece, shown in zip(found, (2, 1), strict=True):
            versions = session.scalars(
                select(PieceVersion).where(PieceVersion.piece_id == piece.id)
                .order_by(PieceVersion.number)
            ).all()  # fmt: skip
            assert [json.loads(v.fields)["text"] for v in versions] == ["First", "Redraft"]
            assert piece.version == shown


def test_the_version_shown_learns_the_core_text_it_was_made_from():
    """Before 0023 a version did not record the Core text it was made from. The one shown
    is known, from its Piece; the others stay unknown."""
    db.migrate()
    with db.session_scope() as session:
        idea = Idea(title="Made from")
        session.add(idea)
        session.flush()
        piece = Piece(idea_id=idea.id, channel="x", format="x_post", drafted_by="m",
                      drafted_at=utcnow(), version=2, made_from_revision=4,
                      made_from_text="The Core text of revision 4.", fields="{}")  # fmt: skip
        session.add(piece)
        session.flush()
        session.add_all(
            PieceVersion(piece_id=piece.id, number=n, fields="{}", made_by="model") for n in (1, 2)
        )

    db.downgrade("0022")
    db.migrate()
    with db.session_scope() as session:
        found = session.scalars(select(PieceVersion).order_by(PieceVersion.number)).all()
        assert [(v.made_from_revision, v.made_from_text) for v in found] == [
            (None, None), (4, "The Core text of revision 4."),
        ]  # fmt: skip
