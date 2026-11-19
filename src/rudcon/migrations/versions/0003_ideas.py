"""Ideas, and the web addresses that go with them.

Revision ID: 0003
Revises: 0002
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "idea",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("note", sa.Text, nullable=False),
        sa.Column(
            "subject_id",
            sa.Integer,
            sa.ForeignKey("subject.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.Column("updated_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_idea_subject_id", "idea", ["subject_id"])
    op.create_index("ix_idea_status", "idea", ["status"])
    op.create_table(
        "idea_link",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "idea_id", sa.Integer, sa.ForeignKey("idea.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("url", sa.String(2000), nullable=False),
        sa.Column("title", sa.String(300), nullable=False),
    )
    op.create_index("ix_idea_link_idea_id", "idea_link", ["idea_id"])


def downgrade() -> None:
    op.drop_index("ix_idea_link_idea_id", table_name="idea_link")
    op.drop_table("idea_link")
    op.drop_index("ix_idea_status", table_name="idea")
    op.drop_index("ix_idea_subject_id", table_name="idea")
    op.drop_table("idea")
