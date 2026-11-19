"""The chat: one conversation per Idea.

Revision ID: 0008
Revises: 0007
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "chat_message",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "idea_id", sa.Integer, sa.ForeignKey("idea.id", ondelete="CASCADE"), nullable=False
        ),  # fmt: skip
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("model", sa.String(120), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("thread", sa.String(60), nullable=False),
        sa.Column("request", sa.Text, nullable=False),
        sa.Column("trail", sa.Text, nullable=False),
        sa.Column("sources", sa.Text, nullable=False),
        sa.Column("inserts", sa.Text, nullable=False),
        sa.Column("search_plan", sa.Text, nullable=False),
        sa.Column("error", sa.String(500), nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_chat_message_idea", "chat_message", ["idea_id", "id"])


def downgrade() -> None:
    op.drop_index("ix_chat_message_idea", "chat_message")
    op.drop_table("chat_message")
