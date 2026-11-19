"""A Piece keeps the version a redraft replaced, with the Author's edits, so it can be
brought back.

Revision ID: 0014
Revises: 0013
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("piece") as batch:
        batch.add_column(sa.Column("other_version", sa.Text, nullable=False, server_default=""))


def downgrade() -> None:
    with op.batch_alter_table("piece") as batch:
        batch.drop_column("other_version")
