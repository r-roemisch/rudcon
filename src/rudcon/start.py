"""The start page (docs/SPEC.md, sections 4.1 and 4.9): what is waiting for the Author, with
the one thing waiting longest to continue; a tile per Channel with its numbers and trends;
and the best Pieces across all Channels."""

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


def _piece_waiting(db: Session, kind: str, condition, since) -> tuple | None:
    row = db.execute(
        select(Piece, Idea.title, since)
        .join(Idea, Idea.id == Piece.idea_id)
        .where(condition)
        .order_by(since, Piece.id)
        .limit(1)
    ).first()
    if row is None:
        return None
    piece, title, at = row
    found = find_format(piece.channel, piece.format)
    return at, {
        "kind": kind, "idea_id": piece.idea_id, "idea_title": title, "piece_id": piece.id,
        "channel": piece.channel, "format_name": found[1].name if found else piece.format,
    }  # fmt: skip


def waiting_longest(db: Session) -> dict | None:
    """The one thing waiting longest for the Author, to continue with: an Idea on Deciding
    (since it went there), a Core text in work (since it last changed), or a Piece waiting
    for a first draft, for approval or for Hand-off (since it got there). Ideas on the Ideas
    screen wait there by design, so the oldest of them is offered only when nothing else
    waits. On a tie, the thing nearer to being published comes first."""
    no_core = ~select(CoreText.id).where(CoreText.idea_id == Idea.id).exists()
    found: list[tuple] = []
    idea = db.scalars(
        select(Idea)
        .where(Idea.status == OPEN, no_core, Idea.deciding_since.is_not(None))
        .order_by(Idea.deciding_since, Idea.id)
        .limit(1)
    ).first()
    if idea is not None:
        found.append((idea.deciding_since, {"kind": "decide", "idea_id": idea.id,
                                            "idea_title": idea.title}))  # fmt: skip
    core = db.execute(
        select(CoreText.updated_at, Idea)
        .join(Idea, Idea.id == CoreText.idea_id)
        .where(CoreText.status == IN_WORK, Idea.status == OPEN)
        .order_by(CoreText.updated_at, CoreText.id)
        .limit(1)
    ).first()
    if core is not None:
        found.append((core[0], {"kind": "write", "idea_id": core[1].id,
                                "idea_title": core[1].title}))  # fmt: skip
    for kind, condition, since in (
        ("draft", (Piece.status == DRAFT) & Piece.drafted_at.is_(None), Piece.created_at),
        ("approve", (Piece.status == DRAFT) & Piece.drafted_at.is_not(None), Piece.drafted_at),
        ("hand_off", Piece.status == APPROVED, func.coalesce(Piece.approved_at, Piece.updated_at)),
    ):  # fmt: skip
        piece = _piece_waiting(db, kind, condition, since)
        if piece is not None:
            found.append(piece)
    if not found:
        idea = db.scalars(
            select(Idea)
            .where(Idea.status == OPEN, no_core, Idea.deciding_since.is_(None))
            .order_by(Idea.created_at, Idea.id)
            .limit(1)
        ).first()
        if idea is None:
            return None
        found.append((idea.created_at, {"kind": "look_at", "idea_id": idea.id,
                                        "idea_title": idea.title}))  # fmt: skip
    nearer = ["hand_off", "approve", "draft", "write", "decide", "look_at"]
    at, longest = min(found, key=lambda item: (item[0], nearer.index(item[1]["kind"])))
    return {"piece_id": None, "channel": None, "format_name": None, **longest,
            "since": at.isoformat(timespec="seconds") + "Z"}  # fmt: skip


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
            "longest": waiting_longest(db),
        },
    }
