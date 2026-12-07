"""Keeping the Channels' numbers (docs/SPEC.md, section 7).

Each refresh leaves a snapshot behind, so trends build up from the day a Connection is
on; where a platform gives past days (YouTube), they are filled in. Numbers per Piece are
matched through the address recorded at Hand-off. A failed refresh keeps the last numbers
on screen with their date (section 9, rule 6).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from rudcon.tables import ChannelDay, ChannelSnapshot, Connection, Piece, PieceNumbers, utcnow

# Which Channels have a Connection in this version (docs/SPEC.md, section 4.4).
CONNECTION_KINDS = {"youtube": "youtube", "x": "x", "website": "none", "linkedin": "none"}

WINDOW = 28  # days: Reach and the trends compare the last 28 days with the 28 before
# YouTube's rule: data whose authorisation could not be re-checked for 30 days is deleted.
UNVERIFIED_DAYS = 30


@dataclass(slots=True)
class Reading:
    """What one refresh read from a platform."""

    account: str
    audience: int | None
    details: dict = field(default_factory=dict)
    # (day, reach that day, audience change that day or None)
    days: list[tuple[date, int, int | None]] = field(default_factory=list)
    # piece id -> its numbers
    pieces: dict[int, dict] = field(default_factory=dict)
    # The platform gives no audience change per day (X): work it out from the snapshots.
    track_audience: bool = False


def connection(db: Session, channel: str) -> Connection:
    found = db.get(Connection, channel)
    if found is None:
        found = Connection(channel=channel, on=False, account="", last_error="")
        db.add(found)
        db.flush()
    return found


def record(db: Session, channel: str, reading: Reading) -> None:
    """File a successful refresh."""
    now = utcnow()
    previous = db.scalars(
        select(ChannelSnapshot.audience)
        .where(ChannelSnapshot.channel == channel, ChannelSnapshot.audience.is_not(None))
        .order_by(ChannelSnapshot.taken_at.desc(), ChannelSnapshot.id.desc())
        .limit(1)
    ).first()
    db.add(
        ChannelSnapshot(
            channel=channel,
            taken_at=now,
            audience=reading.audience,
            details=json.dumps(reading.details),
        )
    )
    for day, reach, change in reading.days:
        row = db.get(ChannelDay, (channel, day))
        if row is None:
            db.add(ChannelDay(channel=channel, day=day, reach=reach, audience_change=change))
        else:
            row.reach = reach
            # No change given (X): keep what earlier refreshes worked out for the day.
            if change is not None:
                row.audience_change = change
    if reading.track_audience and reading.audience is not None and previous is not None:
        today = now.date()
        row = db.get(ChannelDay, (channel, today))
        if row is None:
            row = ChannelDay(channel=channel, day=today, reach=0, audience_change=0)
            db.add(row)
        row.audience_change = (row.audience_change or 0) + reading.audience - previous
    for piece_id, numbers in reading.pieces.items():
        db.add(PieceNumbers(piece_id=piece_id, taken_at=now, numbers=json.dumps(numbers)))
    link = connection(db, channel)
    link.account = reading.account[:200]
    link.last_refresh_at = now
    link.last_success_at = now
    link.last_error = ""


def record_failure(db: Session, channel: str, message: str) -> None:
    link = connection(db, channel)
    link.last_refresh_at = utcnow()
    link.last_error = message[:500]


def forget(db: Session, channel: str) -> None:
    """Delete every number read for a Channel."""
    db.execute(delete(ChannelSnapshot).where(ChannelSnapshot.channel == channel))
    db.execute(delete(ChannelDay).where(ChannelDay.channel == channel))
    pieces = select(Piece.id).where(Piece.channel == channel)
    db.execute(delete(PieceNumbers).where(PieceNumbers.piece_id.in_(pieces)))


def purge_unverified(db: Session, channel: str, now: datetime | None = None) -> bool:
    """Delete a Channel's numbers when its access was last confirmed more than 30 days ago.
    Returns whether anything was deleted."""
    link = db.get(Connection, channel)
    if link is None or link.last_success_at is None:
        return False
    if (now or utcnow()) - link.last_success_at <= timedelta(days=UNVERIFIED_DAYS):
        return False
    had = db.scalar(select(func.count()).where(ChannelSnapshot.channel == channel))
    forget(db, channel)
    link.last_success_at = None
    link.last_error = (
        "Rudcon could not re-check its access to YouTube for 30 days, so it deleted the "
        "numbers it had read, as YouTube's rules require. Connect again to read them anew."
    )
    return bool(had)


# ── Reading the numbers back ──────────────────────────────────────────────────────────


def _iso(moment: datetime | None) -> str | None:
    return moment.isoformat(timespec="seconds") + "Z" if moment else None


def _sum(values: list[int]) -> int | None:
    return sum(values) if values else None


def summary(db: Session, channel: str) -> dict | None:
    """The latest numbers and their trends, or None if nothing was ever read."""
    latest = db.scalars(
        select(ChannelSnapshot)
        .where(ChannelSnapshot.channel == channel)
        .order_by(ChannelSnapshot.taken_at.desc(), ChannelSnapshot.id.desc())
        .limit(1)
    ).first()
    if latest is None:
        return None
    days = db.scalars(
        select(ChannelDay).where(ChannelDay.channel == channel).order_by(ChannelDay.day)
    ).all()
    # The windows end at the last day the platform has numbers for: YouTube's arrive late.
    last_day = days[-1].day if days else None
    current: list[ChannelDay] = []
    before: list[ChannelDay] = []
    if last_day is not None:
        start = last_day - timedelta(days=WINDOW - 1)
        previous_start = start - timedelta(days=WINDOW)
        current = [d for d in days if d.day >= start]
        before = [d for d in days if previous_start <= d.day < start]
    reach = _sum([d.reach for d in current])
    reach_before = _sum([d.reach for d in before]) if len(before) >= WINDOW else None
    changes = [d.audience_change for d in current if d.audience_change is not None]
    audience_change = sum(changes) if changes else None
    return {
        "taken_at": _iso(latest.taken_at),
        "audience": latest.audience,
        "audience_change": audience_change,
        "reach": reach,
        "reach_before": reach_before,
        "window_end": last_day.isoformat() if last_day else None,
        "details": json.loads(latest.details or "{}"),
        "days": [{"day": d.day.isoformat(), "reach": d.reach} for d in days[-90:]],
    }


def latest_numbers(db: Session, piece_ids: list[int]) -> dict[int, dict]:
    """Each Piece's most recent numbers, with when they were read."""
    if not piece_ids:
        return {}
    newest = (
        select(PieceNumbers.piece_id, func.max(PieceNumbers.id).label("id"))
        .where(PieceNumbers.piece_id.in_(piece_ids))
        .group_by(PieceNumbers.piece_id)
        .subquery()
    )
    rows = db.scalars(select(PieceNumbers).join(newest, PieceNumbers.id == newest.c.id)).all()
    return {
        row.piece_id: {**json.loads(row.numbers or "{}"), "taken_at": _iso(row.taken_at)}
        for row in rows
    }


def connection_view(link: Connection | None) -> dict:
    return {
        "on": bool(link and link.on),
        "account": link.account if link else "",
        "connected_at": _iso(link.connected_at) if link else None,
        "last_refresh_at": _iso(link.last_refresh_at) if link else None,
        "last_success_at": _iso(link.last_success_at) if link else None,
        "last_error": link.last_error if link else "",
    }
