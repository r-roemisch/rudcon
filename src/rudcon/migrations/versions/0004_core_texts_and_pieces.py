"""Core texts and Pieces.

Revision ID: 0004
Revises: 0003
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "core_text",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "idea_id", sa.Integer, sa.ForeignKey("idea.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("revision", sa.Integer, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
        sa.Column("finished_at", sa.DateTime, nullable=True),
    )
    op.create_index("ix_core_text_idea_id", "core_text", ["idea_id"], unique=True)
    op.create_table(
        "piece",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "idea_id", sa.Integer, sa.ForeignKey("idea.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("channel", sa.String(20), nullable=False),
        sa.Column("format", sa.String(30), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("made_from_revision", sa.Integer, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_piece_idea_id", "piece", ["idea_id"])
    op.create_index("ix_piece_channel", "piece", ["channel"])
    op.create_index("ix_piece_status", "piece", ["status"])


def downgrade() -> None:
    op.drop_index("ix_piece_status", table_name="piece")
    op.drop_index("ix_piece_channel", table_name="piece")
    op.drop_index("ix_piece_idea_id", table_name="piece")
    op.drop_table("piece")
    op.drop_index("ix_core_text_idea_id", table_name="core_text")
    op.drop_table("core_text")
