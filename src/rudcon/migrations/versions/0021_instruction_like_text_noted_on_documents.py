"""A document records the places in it that read like an instruction to a Model.

Filled when a document is added. Documents added before stay empty until their page is
first opened, which checks them then.

Revision ID: 0021
Revises: 0020
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0021"
down_revision = "0020"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("document") as batch:
        batch.add_column(sa.Column("instruction_like", sa.Text, nullable=False, server_default=""))


def downgrade() -> None:
    with op.batch_alter_table("document") as batch:
        batch.drop_column("instruction_like")
