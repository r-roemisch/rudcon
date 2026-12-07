"""Ideas get a step of their own between capturing and writing: an Idea on Deciding says
since when, and keeps the answer to "Has it been done?" (docs/SPEC.md, section 4.2).

Revision ID: 0018
Revises: 0017
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("idea") as batch:
        batch.add_column(sa.Column("deciding_since", sa.DateTime, nullable=True))
        batch.add_column(sa.Column("done_check", sa.Text, nullable=False, server_default=""))


def downgrade() -> None:
    with op.batch_alter_table("idea") as batch:
        batch.drop_column("done_check")
        batch.drop_column("deciding_since")
