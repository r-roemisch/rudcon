"""Subjects and the Knowledge base: documents, their passages and the word index.

The Author's three Subjects are created here, so they exist from the first start. The
meaning index (passage_vec) is made when the first vectors arrive, because its width
depends on the embedding Model (rudcon.knowledge.index).

Revision ID: 0002
Revises: 0001
"""

from __future__ import annotations

from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

SUBJECTS = [
    (
        "AI implementation for non-technical people",
        "How people without a technical background bring AI into their work and "
        "organisation: use cases, tools, rollout, costs, risks.",
    ),
    (
        "AI security",
        "How AI systems are attacked and defended: prompt injection, agent and tool "
        "security, data leakage, red teaming, standards.",
    ),
    (
        "AI development",
        "How AI applications are built: model APIs, agents, retrieval, evaluation, "
        "running them in production.",
    ),
]


def upgrade() -> None:
    subject = op.create_table(
        "subject",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(120), nullable=False, unique=True),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_table(
        "document",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "subject_id",
            sa.Integer,
            sa.ForeignKey("subject.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("media_type", sa.String(40), nullable=False),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("origin", sa.String(20), nullable=False),
        sa.Column("url", sa.String(2000), nullable=False),
        sa.Column("filename", sa.String(300), nullable=False),
        sa.Column("stored_path", sa.String(500), nullable=False),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("page_count", sa.Integer, nullable=True),
        sa.Column("meaning_error", sa.String(300), nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_document_subject_id", "document", ["subject_id"])
    op.create_index("ix_document_content_hash", "document", ["content_hash"])
    op.create_table(
        "passage",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("source_kind", sa.String(20), nullable=False),
        sa.Column("source_id", sa.Integer, nullable=False),
        sa.Column("subject_id", sa.Integer, nullable=False),
        sa.Column("mine", sa.Boolean, nullable=False),
        sa.Column("ordinal", sa.Integer, nullable=False),
        sa.Column("text", sa.Text, nullable=False),
        sa.Column("heading", sa.String(300), nullable=False),
        sa.Column("page", sa.Integer, nullable=True),
        sa.Column("embedded", sa.Boolean, nullable=False),
    )
    op.create_index("ix_passage_source", "passage", ["source_kind", "source_id"])
    op.create_index("ix_passage_subject_id", "passage", ["subject_id"])
    # The word index. Its rowid is the passage id. `context` holds the title and headings a
    # passage sits under, so a search finds it by what it belongs to as well.
    op.execute(
        "CREATE VIRTUAL TABLE passage_fts USING fts5(text, context, tokenize='porter unicode61')"
    )

    now = datetime.now(UTC).replace(tzinfo=None)
    op.bulk_insert(
        subject,
        [{"name": name, "description": text, "created_at": now} for name, text in SUBJECTS],
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS passage_vec")
    op.execute("DROP TABLE IF EXISTS passage_fts")
    op.drop_index("ix_passage_subject_id", table_name="passage")
    op.drop_index("ix_passage_source", table_name="passage")
    op.drop_table("passage")
    op.drop_index("ix_document_content_hash", table_name="document")
    op.drop_index("ix_document_subject_id", table_name="document")
    op.drop_table("document")
    op.drop_table("subject")
