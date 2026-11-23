"""Next Piece (docs/SPEC.md, section 4.9): the Pieces waiting for the Author, across all
Channels, as one line to go through.

Drafts, drafted or not, and approved Pieces waiting for Hand-off stand in it: those with a
planned day first, the earliest first, then in the order they were sent. A Piece's page
shows its place in the line and the Pieces before and after it.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from rudcon.piece_basics import channel_format
from rudcon.tables import APPROVED, DRAFT, Idea, Piece


def _in_line(piece: Piece) -> tuple:
    """Where a Piece stands in the waiting line: those with a planned day first, the
    earliest first, then in the order they were sent."""
    return (piece.planned_for is None, piece.planned_for or date.min, piece.id)


def waiting(db: Session) -> list[Piece]:
    """The Pieces waiting for the Author across all Channels, in the order Next Piece goes
    through them: drafts (drafted or not) and approved Pieces waiting for Hand-off."""
    found = db.scalars(select(Piece).where(Piece.status.in_((DRAFT, APPROVED)))).all()
    return sorted(found, key=_in_line)


def _brief(db: Session, piece: Piece | None) -> dict | None:
    if piece is None:
        return None
    _channel, fmt = channel_format(piece)
    idea = db.get(Idea, piece.idea_id)
    return {
        "id": piece.id,
        "channel": piece.channel,
        "format_name": fmt.name,
        "idea_title": idea.title if idea else "",
        "status": piece.status,
    }


def queue(db: Session, piece: Piece) -> dict:
    """Where a Piece is in the waiting line, and the Pieces before and after it. The line
    goes round: after the last comes the first. A Piece no longer waiting, such as one just
    published, has no place in it, and its next is the first that came after it."""
    line = waiting(db)
    ids = [p.id for p in line]
    position = ids.index(piece.id) + 1 if piece.id in ids else None
    others = [p for p in line if p.id != piece.id]
    later = [p for p in others if _in_line(p) > _in_line(piece)]
    earlier = [p for p in others if _in_line(p) < _in_line(piece)]
    after = (later or others or [None])[0]
    before = (earlier or others or [None])[-1]
    return {
        "position": position,
        "total": len(line),
        "previous": _brief(db, before),
        "next": _brief(db, after),
    }


def pieces_left(db: Session, idea_id: int) -> int:
    """How many of an Idea's Pieces are not published yet."""
    return len(
        db.scalars(
            select(Piece.id).where(Piece.idea_id == idea_id, Piece.status.in_((DRAFT, APPROVED)))
        ).all()
    )
