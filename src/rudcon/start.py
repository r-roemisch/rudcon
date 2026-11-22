"""The start page (docs/SPEC.md, section 4.1): a tile per Channel with its numbers and
trends, the best Pieces across all Channels, and what is waiting for the Author."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from rudcon.channels import CHANNELS, find_format
from rudcon.stats import store
from rudcon.tables import (
    APPROVED,
    DRAFT,
    IN_WORK,
    OPEN,
    PUBLISHED,
    Connection,
    CoreText,
    Idea,
    Piece,
)  # fmt: skip

BEST = 5


def _tile(db: Session, key: str, name: str) -> dict:
    kind = store.CONNECTION_KINDS[key]
    link = db.get(Connection, key)
    numbers = store.summary(db, key) if kind != "none" else None
    return {
        "channel": key,
        "name": name,
        "kind": kind,
        "on": bool(link and link.on),
        "last_error": link.last_error if link else "",
        "numbers": None if numbers is None else {
            key: numbers[key]
            for key in ("taken_at", "audience", "audience_change", "reach", "reach_before")
        },
    }  # fmt: skip


def _score(numbers: dict) -> tuple[int, str] | None:
    """How many people a published Piece reached, as its platform counts it."""
    for key, label in (("views", "views"), ("impressions", "impressions")):
        value = numbers.get(key)
        if isinstance(value, int):
            return value, label
    return None


def best_pieces(db: Session) -> list[dict]:
    rows = db.execute(
        select(Piece, Idea.title)
        .join(Idea, Idea.id == Piece.idea_id)
        .where(Piece.status == PUBLISHED)
    ).all()
    numbers = store.latest_numbers(db, [piece.id for piece, _title in rows])
    scored = []
    for piece, title in rows:
        score = _score(numbers.get(piece.id) or {})
        if score is None:
            continue
        found = find_format(piece.channel, piece.format)
        scored.append({
            "id": piece.id, "idea_id": piece.idea_id, "idea_title": title,
            "channel": piece.channel, "channel_name": found[0].name if found else piece.channel,
            "format_name": found[1].name if found else piece.format, "url": piece.url,
            "score": score[0], "score_label": score[1],
        })  # fmt: skip
    scored.sort(key=lambda row: row["score"], reverse=True)
    return scored[:BEST]


def _by_channel(db: Session, condition) -> dict:
    rows = db.execute(
        select(Piece.channel, func.count()).where(condition).group_by(Piece.channel)
    ).all()
    counts = {channel: int(count) for channel, count in rows}
    return {"total": sum(counts.values()), "by_channel": counts}


def _ideas_on(db: Session, deciding: bool) -> int:
    """Open Ideas without a Core text, on Ideas or on Deciding (docs/SPEC.md, section 4.2)."""
    on_deciding = Idea.deciding_since.is_not(None)
    found = db.scalar(
        select(func.count())
        .select_from(Idea)
        .where(
            Idea.status == OPEN,
            ~select(CoreText.id).where(CoreText.idea_id == Idea.id).exists(),
            on_deciding if deciding else ~on_deciding,
        )
    )
    return int(found or 0)


def view(db: Session) -> dict:
    in_work = db.scalar(
        select(func.count())
        .select_from(CoreText)
        .join(Idea, Idea.id == CoreText.idea_id)
        .where(CoreText.status == IN_WORK, Idea.status == OPEN)
    )
    return {
        "tiles": [_tile(db, channel.key, channel.name) for channel in CHANNELS],
        "best": best_pieces(db),
        "waiting": {
            "ideas_to_look_at": _ideas_on(db, deciding=False),
            "ideas_to_decide": _ideas_on(db, deciding=True),
            "core_texts_in_work": int(in_work or 0),
            "to_approve": _by_channel(db, (Piece.status == DRAFT) & Piece.drafted_at.is_not(None)),
            "to_draft": _by_channel(db, (Piece.status == DRAFT) & Piece.drafted_at.is_(None)),
            "to_hand_off": _by_channel(db, Piece.status == APPROVED),
        },
    }
