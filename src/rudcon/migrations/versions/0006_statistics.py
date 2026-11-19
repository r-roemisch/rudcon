"""Statistics: Connections, snapshots of each Channel, its days, and numbers per Piece.

Revision ID: 0006
Revises: 0005
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "connection",
        sa.Column("channel", sa.String(20), primary_key=True),
        sa.Column("on", sa.Boolean, nullable=False),
        sa.Column("account", sa.String(200), nullable=False),
        sa.Column("connected_at", sa.DateTime, nullable=True),
        sa.Column("last_refresh_at", sa.DateTime, nullable=True),
        sa.Column("last_success_at", sa.DateTime, nullable=True),
        sa.Column("last_error", sa.String(500), nullable=False),
    )
    op.create_table(
        "channel_snapshot",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("channel", sa.String(20), nullable=False),
        sa.Column("taken_at", sa.DateTime, nullable=False),
        sa.Column("audience", sa.Integer, nullable=True),
        sa.Column("details", sa.Text, nullable=False),
    )
    op.create_index("ix_channel_snapshot_taken", "channel_snapshot", ["channel", "taken_at"])
    op.create_table(
        "channel_day",
        sa.Column("channel", sa.String(20), primary_key=True),
        sa.Column("day", sa.Date, primary_key=True),
        sa.Column("reach", sa.Integer, nullable=False),
        sa.Column("audience_change", sa.Integer, nullable=True),
    )
    op.create_table(
        "piece_numbers",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "piece_id", sa.Integer, sa.ForeignKey("piece.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("taken_at", sa.DateTime, nullable=False),
        sa.Column("numbers", sa.Text, nullable=False),
    )
    op.create_index("ix_piece_numbers_piece", "piece_numbers", ["piece_id", "taken_at"])


def downgrade() -> None:
    op.drop_index("ix_piece_numbers_piece", "piece_numbers")
    op.drop_table("piece_numbers")
    op.drop_table("channel_day")
    op.drop_index("ix_channel_snapshot_taken", "channel_snapshot")
    op.drop_table("channel_snapshot")
    op.drop_table("connection")
