"""The spending ledger keeps the effort each call was sent with and the tokens the Model
spent thinking.

Revision ID: 0015
Revises: 0014
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("model_call") as batch:
        batch.add_column(
            sa.Column("reasoning_tokens", sa.Integer, nullable=False, server_default="0")
        )
        batch.add_column(sa.Column("effort", sa.String(10), nullable=False, server_default=""))


def downgrade() -> None:
    with op.batch_alter_table("model_call") as batch:
        batch.drop_column("effort")
        batch.drop_column("reasoning_tokens")
