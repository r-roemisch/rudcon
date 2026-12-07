"""A Piece as the screens get it (docs/SPEC.md, sections 4.4 and 4.9).

Everything a screen shows of a Piece comes from here in one answer: its parts and what
keeps it from approval, whether a Model is drafting or reading it right now, why its last
draft failed, every version of its draft, whether the Core text changed since, the latest
reading of whether it reads as AI-written, the Author's thumb, and its numbers once it is
published.
"""

from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from rudcon import feedback, lengths, running
from rudcon.draft_failures import draft_failure
from rudcon.draft_versions import versions_view
from rudcon.errors import RudconError
from rudcon.llm import catalogue
from rudcon.piece_basics import _iso, channel_format, fields_of, render
from rudcon.stats import store as stats_store
from rudcon.tables import PUBLISHED, CoreText, Idea, Piece, Verdict


def view(db: Session, piece: Piece) -> dict:
    channel, fmt = channel_format(piece)
    core = db.scalar(select(CoreText).where(CoreText.idea_id == piece.idea_id))
    idea = db.get(Idea, piece.idea_id)
    fields = fields_of(piece)
    drafted = bool(piece.drafted_at)
    return {
        "id": piece.id,
        "idea_id": piece.idea_id,
        "idea_title": idea.title if idea else "",
        "channel": channel.key,
        "channel_name": channel.name,
        "format": fmt.key,
        "format_name": fmt.name,
        "status": piece.status,
        "drafted": drafted,
        # A Model is drafting or redrafting it right now, asked from this or another screen,
        # or it waits for its turn after a Send.
        "drafting": running.is_running("draft", piece.id),
        # Why its draft, made on the server after a Send, failed.
        "draft_error": None if drafted else draft_failure(piece.id),
        # Its new draft is being read for whether it sounds AI-written.
        "ai_reading": running.is_running("ai reading", piece.id),
        "fields": fields,
        "problems": lengths.problems(fmt, fields) if drafted else [],
        "revision": piece.revision,
        "older_than_core_text": core is not None
        and drafted
        and piece.made_from_revision < core.revision,
        "drafted_by": piece.drafted_by,
        "drafted_by_name": _model_name(piece.drafted_by),
        "redraft_notes": json.loads(piece.redraft_notes or "[]"),
        # Every version of the draft, and which one it shows (docs/SPEC.md, section 4.9).
        "versions": versions_view(db, piece),
        "planned_for": piece.planned_for.isoformat() if piece.planned_for else None,
        "url": piece.url,
        "exported_to": piece.exported_to,
        "ai_written": _ai_written(db, piece, fields),
        "thumb": feedback.thumb(db, "piece", piece.id),
        "numbers": (
            stats_store.latest_numbers(db, [piece.id]).get(piece.id)
            if piece.status == PUBLISHED
            else None
        ),
        "created_at": _iso(piece.created_at),
        "drafted_at": _iso(piece.drafted_at),
        "approved_at": _iso(piece.approved_at),
        "published_at": _iso(piece.published_at),
    }


def _model_name(model_id: str | None) -> str:
    if not model_id:
        return ""
    try:
        spec = catalogue.load().models.get(model_id)
    except RudconError:
        spec = None
    return spec.name if spec else model_id


def _ai_written(db: Session, piece: Piece, fields: dict) -> dict | None:
    """The latest reading of whether the Piece reads as AI-written (rudcon.judge)."""
    verdict = db.scalars(
        select(Verdict)
        .where(Verdict.target == "piece", Verdict.target_id == piece.id)
        .order_by(Verdict.id.desc())
        .limit(1)
    ).first()
    if verdict is None:
        return None
    results = json.loads(verdict.results or "[]")
    if not results:
        return None
    _channel, fmt = channel_format(piece)
    current = render(fmt, {part.key: fields.get(part.key) for part in fmt.parts if part.by_model})
    return {
        **results[0],
        "verdict_id": verdict.id,
        "model": verdict.model,
        # The Author changed the text since it was judged.
        "outdated": current.strip() != verdict.judged.strip(),
    }
