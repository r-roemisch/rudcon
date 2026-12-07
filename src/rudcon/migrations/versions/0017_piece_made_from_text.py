"""A Piece keeps the Core text it was drafted from, so that the Core text's changes since
can be brought into it.

Revision ID: 0017
Revises: 0016
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("piece") as batch:
        batch.add_column(sa.Column("made_from_text", sa.Text, nullable=False, server_default=""))


def downgrade() -> None:
    with op.batch_alter_table("piece") as batch:
        batch.drop_column("made_from_text")
