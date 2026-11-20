"""The effort setting is gone, so the spending ledger no longer keeps the effort a call was
sent with. The tokens the Model spent thinking stay.

Revision ID: 0016
Revises: 0015
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("model_call") as batch:
        batch.drop_column("effort")


def downgrade() -> None:
    with op.batch_alter_table("model_call") as batch:
        batch.add_column(sa.Column("effort", sa.String(10), nullable=False, server_default=""))
