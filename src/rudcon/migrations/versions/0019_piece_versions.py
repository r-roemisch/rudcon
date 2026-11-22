"""Every version of a Piece's draft is kept, not just the one a redraft replaced.

The draft, each redraft and each bringing in of the Core text's changes is a version of its
own; the Piece shows one of them, with the Author's edits. The one other version kept so
far becomes an earlier or later version.

Revision ID: 0019
Revises: 0018
"""

from __future__ import annotations

import json
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def upgrade() -> None:
    # Read what is kept first: changing the piece table copies it, and with foreign keys on,
    # dropping the old copy would take any versions already pointing at it along.
    connection = op.get_bind()
    rows = connection.execute(
        sa.text(
            "SELECT id, fields, other_version, drafted_by, drafted_at FROM piece "
            "WHERE drafted_at IS NOT NULL"
        )
    ).all()
    with op.batch_alter_table("piece") as batch:
        batch.add_column(sa.Column("version", sa.Integer, nullable=False, server_default="0"))
        batch.drop_column("other_version")
    op.create_table(
        "piece_version",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "piece_id", sa.Integer, sa.ForeignKey("piece.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("number", sa.Integer, nullable=False),
        sa.Column("fields", sa.Text, nullable=False),
        sa.Column("made_by", sa.String(20), nullable=False),
        sa.Column("note", sa.Text, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.UniqueConstraint("piece_id", "number", name="uq_piece_version_number"),
    )
    op.create_index("ix_piece_version_piece_id", "piece_version", ["piece_id"])

    insert = sa.text(
        "INSERT INTO piece_version (piece_id, number, fields, made_by, note, created_at) "
        "VALUES (:piece, :number, :fields, :made_by, '', :at)"
    )
    for piece_id, fields, other_version, drafted_by, drafted_at in rows:
        made_by = "model" if drafted_by else "author"
        try:
            other = json.loads(other_version or "{}")
        except json.JSONDecodeError:
            other = {}
        kept = json.dumps(other["fields"], ensure_ascii=False) if other.get("fields") else None
        at = drafted_at or _now()
        if kept is None:
            versions, shown = [(fields, made_by)], 1
        elif other.get("is") == "redraft":  # the older version was brought back
            versions, shown = [(fields, made_by), (kept, "redraft")], 1
        else:  # the kept one came before the redraft shown now
            versions, shown = [(kept, made_by), (fields, "redraft")], 2
        for number, (value, by) in enumerate(versions, start=1):
            connection.execute(
                insert,
                {
                    "piece": piece_id,
                    "number": number,
                    "fields": value,
                    "made_by": by,
                    "at": at,
                },  # fmt: skip
            )
        connection.execute(
            sa.text("UPDATE piece SET version = :shown WHERE id = :piece"),
            {"shown": shown, "piece": piece_id},
        )


def downgrade() -> None:
    connection = op.get_bind()
    # The one other version kept before: the newest version not shown.
    kept: dict[int, str] = {}
    pieces = connection.execute(sa.text("SELECT id, version FROM piece WHERE version > 0")).all()
    for piece_id, shown in pieces:
        other = connection.execute(
            sa.text(
                "SELECT number, fields FROM piece_version WHERE piece_id = :piece "
                "AND number != :shown ORDER BY number DESC LIMIT 1"
            ),
            {"piece": piece_id, "shown": shown},
        ).first()
        if other is not None:
            number, fields = other
            was = "before_redraft" if number < shown else "redraft"
            kept[piece_id] = json.dumps({"fields": json.loads(fields), "is": was})
    op.drop_index("ix_piece_version_piece_id", "piece_version")
    op.drop_table("piece_version")
    with op.batch_alter_table("piece") as batch:
        batch.add_column(sa.Column("other_version", sa.Text, nullable=False, server_default=""))
        batch.drop_column("version")
    for piece_id, value in kept.items():
        connection.execute(
            sa.text("UPDATE piece SET other_version = :kept WHERE id = :piece"),
            {"kept": value, "piece": piece_id},
        )
