"""Each answer of the chat and each Suggestion records which instructions were used.

`prompts` is the version of the task's instructions (rudcon.prompt_versions), as migration
0022 added it to every Model call and every version of a draft. An answer or a Suggestion
is what the Author gives thumbs to and accepts or dismisses, so with the version beside
its Model, that Feedback can be set against the instructions the Model had. What was made
before stays empty: its instructions are not known.

Revision ID: 0024
Revises: 0023
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0024"
down_revision = "0023"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("chat_message") as batch:
        batch.add_column(sa.Column("prompts", sa.String(12), nullable=False, server_default=""))
    with op.batch_alter_table("suggestion") as batch:
        batch.add_column(sa.Column("prompts", sa.String(12), nullable=False, server_default=""))


def downgrade() -> None:
    with op.batch_alter_table("suggestion") as batch:
        batch.drop_column("prompts")
    with op.batch_alter_table("chat_message") as batch:
        batch.drop_column("prompts")
