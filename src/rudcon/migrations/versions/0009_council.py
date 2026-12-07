"""The Council's rounds.

Revision ID: 0009
Revises: 0008
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "council_round",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "idea_id", sa.Integer, sa.ForeignKey("idea.id", ondelete="CASCADE"), nullable=False
        ),  # fmt: skip
        sa.Column("question", sa.Text, nullable=False),
        sa.Column("seats", sa.Text, nullable=False),
        sa.Column("strong", sa.Boolean, nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("thread", sa.String(60), nullable=False),
        sa.Column("opinions", sa.Text, nullable=False),
        sa.Column("replies", sa.Text, nullable=False),
        sa.Column("summary", sa.Text, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_council_round_idea", "council_round", ["idea_id", "id"])


def downgrade() -> None:
    op.drop_index("ix_council_round_idea", "council_round")
    op.drop_table("council_round")
