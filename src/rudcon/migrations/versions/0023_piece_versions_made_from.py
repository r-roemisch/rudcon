"""Each version of a Piece's draft records the Core text it was made from.

Bringing back a version brings back how old its Core text is: a version made before the
Core text's last changes shows as older than the Core text again. For a version made
before, only the one shown is known: the Piece records the Core text it was made from.
The others stay unknown (None), and bringing them back leaves the record as it is.

Revision ID: 0023
Revises: 0022
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0023"
down_revision = "0022"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("piece_version") as batch:
        batch.add_column(sa.Column("made_from_revision", sa.Integer, nullable=True))
        batch.add_column(sa.Column("made_from_text", sa.Text, nullable=True))
    op.execute(
        "UPDATE piece_version SET "
        "made_from_revision = (SELECT made_from_revision FROM piece "
        "WHERE piece.id = piece_version.piece_id), "
        "made_from_text = (SELECT made_from_text FROM piece "
        "WHERE piece.id = piece_version.piece_id) "
        "WHERE number = (SELECT version FROM piece WHERE piece.id = piece_version.piece_id)"
    )


def downgrade() -> None:
    with op.batch_alter_table("piece_version") as batch:
        batch.drop_column("made_from_text")
        batch.drop_column("made_from_revision")
