"""Each Model call records the request that caused it.

The same id is on the request's log lines, so a failure can be followed from the screen's
message through the log to the calls it paid for. Calls made before have none.

Revision ID: 0020
Revises: 0019
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0020"
down_revision = "0019"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("model_call") as batch:
        batch.add_column(sa.Column("request_id", sa.String(64), nullable=False, server_default=""))


def downgrade() -> None:
    with op.batch_alter_table("model_call") as batch:
        batch.drop_column("request_id")
