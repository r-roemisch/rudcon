"""Suggestion runs and Suggestions, including Sharpen's variants.

Revision ID: 0010
Revises: 0009
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "suggestion_run",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("subjects", sa.Text, nullable=False),
        sa.Column("tools", sa.Text, nullable=False),
        sa.Column("model", sa.String(120), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("thread", sa.String(60), nullable=False),
        sa.Column("trail", sa.Text, nullable=False),
        sa.Column("search_plan", sa.Text, nullable=False),
        sa.Column("error", sa.String(500), nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_table(
        "suggestion",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "run_id",
            sa.Integer,
            sa.ForeignKey("suggestion_run.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("note", sa.Text, nullable=False),
        sa.Column("reason", sa.String(500), nullable=False),
        sa.Column("rests_on", sa.Text, nullable=False),
        sa.Column(
            "subject_id",
            sa.Integer,
            sa.ForeignKey("subject.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column(
            "idea_id", sa.Integer, sa.ForeignKey("idea.id", ondelete="SET NULL"), nullable=True
        ),
        sa.Column("model", sa.String(120), nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("decided_at", sa.DateTime, nullable=True),
    )
    op.create_index("ix_suggestion_status", "suggestion", ["status", "id"])


def downgrade() -> None:
    op.drop_index("ix_suggestion_status", "suggestion")
    op.drop_table("suggestion")
    op.drop_table("suggestion_run")
