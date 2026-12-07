"""Each Model call and each version of a Piece's draft record which instructions were used.

`prompts` is the version of the task's instructions (rudcon.prompt_versions): a short hash
of the text Rudcon ships. A version of a draft also records the Model that wrote it. What
was made before stays empty: its instructions are not known.

Revision ID: 0022
Revises: 0021
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0022"
down_revision = "0021"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("model_call") as batch:
        batch.add_column(sa.Column("prompts", sa.String(12), nullable=False, server_default=""))
    with op.batch_alter_table("piece_version") as batch:
        batch.add_column(sa.Column("model", sa.String(120), nullable=False, server_default=""))
        batch.add_column(sa.Column("prompts", sa.String(12), nullable=False, server_default=""))


def downgrade() -> None:
    with op.batch_alter_table("piece_version") as batch:
        batch.drop_column("prompts")
        batch.drop_column("model")
    with op.batch_alter_table("model_call") as batch:
        batch.drop_column("prompts")
