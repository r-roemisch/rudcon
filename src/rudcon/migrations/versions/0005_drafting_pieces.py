"""Pieces get drafted, approved and handed off: their parts, first draft, redraft notes,
revision, planned day, published address and Markdown file.

Revision ID: 0005
Revises: 0004
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

COLUMNS = [
    sa.Column("fields", sa.Text, nullable=False, server_default="{}"),
    sa.Column("first_draft", sa.Text, nullable=False, server_default=""),
    sa.Column("redraft_notes", sa.Text, nullable=False, server_default="[]"),
    sa.Column("revision", sa.Integer, nullable=False, server_default="0"),
    sa.Column("drafted_by", sa.String(120), nullable=False, server_default=""),
    sa.Column("drafted_at", sa.DateTime, nullable=True),
    sa.Column("approved_at", sa.DateTime, nullable=True),
    sa.Column("planned_for", sa.Date, nullable=True),
    sa.Column("url", sa.String(2000), nullable=False, server_default=""),
    sa.Column("published_at", sa.DateTime, nullable=True),
    sa.Column("exported_to", sa.String(1000), nullable=False, server_default=""),
]


def upgrade() -> None:
    with op.batch_alter_table("piece") as batch:
        for column in COLUMNS:
            batch.add_column(column)


def downgrade() -> None:
    with op.batch_alter_table("piece") as batch:
        for column in reversed(COLUMNS):
            batch.drop_column(column.name)
