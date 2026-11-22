"""Feedback (docs/SPEC.md, section 6.8): what the Author's actions say about a Model's
output, kept with what it refers to.

Thumbs and the reason for dropping an Idea are the kinds the Author gives on purpose. The
others are collected without extra work, at the moment the Author acts: the edits to a draft
when it is approved, a redraft note when it is sent, a decision on a Suggestion, a
correction to a Verdict.
Statistics of published Pieces are kept in piece_numbers by the Connections.

Feedback changes nothing by itself. A review turns it into Lessons the Author switches on
(rudcon.lessons).
"""

from __future__ import annotations

import json
from collections import defaultdict

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from rudcon.errors import RudconError
from rudcon.llm.catalogue import load
from rudcon.tables import Feedback, PieceNumbers, Verdict, utcnow

THUMB = "thumb"
EDIT = "edit"
REDRAFT_NOTE = "redraft_note"
SUGGESTION = "suggestion"
CORRECTION = "correction"
DROP = "drop"
KINDS = (THUMB, EDIT, REDRAFT_NOTE, SUGGESTION, CORRECTION, DROP)

# What a thumb can be given on, and the place a Lesson from it would belong to.
THUMB_TARGETS = {
    "suggestion": "suggest",
    "chat_message": "chat",
    "council_round": "council",
    "piece": "adapt",
}


def _find(db: Session, kind: str, target: str, target_id: int, sub: str) -> Feedback | None:
    return db.scalar(
        select(Feedback).where(
            Feedback.kind == kind,
            Feedback.target == target,
            Feedback.target_id == target_id,
            Feedback.sub == sub,
            Feedback.target_gone.is_(False),
        )
    )


def record(
    db: Session,
    kind: str,
    target: str,
    target_id: int,
    *,
    model: str,
    place: str,
    value: dict,
    sub: str = "",
    replace: bool = False,
) -> Feedback:
    """Keep one piece of Feedback. With `replace`, an earlier one on the same thing is
    updated instead of added: a thumb changed, a correction changed."""
    found = _find(db, kind, target, target_id, sub) if replace else None
    if found is None:
        found = Feedback(kind=kind, target=target, target_id=target_id, sub=sub)
        db.add(found)
    found.model, found.place = model, place
    found.value = json.dumps(value, ensure_ascii=False)
    found.created_at, found.reviewed_at = utcnow(), None
    db.flush()
    return found


def forget(db: Session, kind: str, target: str, target_id: int, sub: str = "") -> None:
    found = _find(db, kind, target, target_id, sub)
    if found is not None:
        db.delete(found)


def removed(db: Session, target: str, ids: list[int]) -> None:
    """Records were removed: a withdrawn Piece, a deleted Idea, a discarded chat answer,
    Council round or Suggestion run. Their Verdicts go with them. Their Feedback stays as
    learning material, marked as about something removed, and so does the Feedback on
    their Verdicts (the corrections calibration rests on): SQLite gives a new record the
    number of a removed one, and the new one must start clean."""
    if not ids:
        return
    verdicts = db.scalars(
        select(Verdict.id).where(Verdict.target == target, Verdict.target_id.in_(ids))
    ).all()
    for kind, gone in ((target, ids), ("verdict", list(verdicts))):
        if gone:
            db.execute(
                update(Feedback)
                .where(Feedback.target == kind, Feedback.target_id.in_(gone))
                .values(target_gone=True)
            )
    if verdicts:
        db.execute(delete(Verdict).where(Verdict.id.in_(verdicts)))


# ── Thumbs ────────────────────────────────────────────────────────────────────────────


def thumb(db: Session, target: str, target_id: int, sub: str = "") -> dict | None:
    found = _find(db, THUMB, target, target_id, sub)
    if found is None:
        return None
    value = json.loads(found.value)
    return {"up": value.get("up"), "reason": value.get("reason", "")}


def give_thumb(
    db: Session,
    target: str,
    target_id: int,
    sub: str,
    up: bool | None,
    reason: str,
    *,
    model: str,
    place: str,
    extra: dict | None = None,
) -> dict | None:
    """Thumbs up (True), down (False), or taken back (None), with an optional reason."""
    if target not in THUMB_TARGETS:
        raise RudconError(
            "Thumbs can be given on Suggestions, chat answers, Council opinions and Piece drafts.",
            code="invalid_input",
            status=422,
        )
    if up is None:
        forget(db, THUMB, target, target_id, sub)
        return None
    value = {"up": up, "reason": " ".join(reason.split())[:500], **(extra or {})}
    record(
        db, THUMB, target, target_id, sub=sub, model=model, place=place, value=value, replace=True
    )
    return {"up": up, "reason": value["reason"]}


def by_model(db: Session) -> dict:
    """Thumbs per Model, and per Council seat, for the Models page."""
    rows = db.scalars(select(Feedback).where(Feedback.kind == THUMB)).all()
    models: dict[str, dict] = defaultdict(lambda: {"up": 0, "down": 0})
    seats: dict[str, dict] = defaultdict(lambda: {"up": 0, "down": 0})
    for row in rows:
        value = json.loads(row.value)
        key = "up" if value.get("up") else "down"
        models[row.model][key] += 1
        if row.target == "council_round" and value.get("seat_name"):
            seats[value["seat_name"]][key] += 1
    catalogue = load().models
    return {
        "models": sorted(
            (
                {"model": m, "name": catalogue[m].name if m in catalogue else m, **counts}
                for m, counts in models.items()
            ),
            key=lambda r: -(r["up"] + r["down"]),
        ),
        "seats": sorted(
            ({"seat": s, **counts} for s, counts in seats.items()), key=lambda r: r["seat"]
        ),
    }


def counts(db: Session, *, unreviewed: bool = False) -> dict:
    """How much Feedback there is, per kind; with `unreviewed`, since the last review."""
    query = select(Feedback.kind, func.count()).group_by(Feedback.kind)
    if unreviewed:
        query = query.where(Feedback.reviewed_at.is_(None))
    found = {kind: 0 for kind in KINDS}
    found.update({kind: int(n) for kind, n in db.execute(query).all()})
    found["numbers"] = int(db.scalar(select(func.count(func.distinct(PieceNumbers.piece_id)))) or 0)
    return found


# ── Collected without extra work ──────────────────────────────────────────────────────


def draft_edited(db: Session, piece, fmt, first: dict, approved: dict) -> None:
    """At approval: what the Author changed in the Model's first draft, if anything."""
    parts = [p.key for p in fmt.parts if p.by_model]
    changed = [k for k in parts if first.get(k) != approved.get(k)]
    if not changed:
        return
    record(
        db,
        EDIT,
        "piece",
        piece.id,
        model=piece.drafted_by,
        place=piece.channel,
        value={
            "format": fmt.key,
            "changed": changed,
            "first": {k: first.get(k) for k in parts},
            "approved": {k: approved.get(k) for k in parts},
        },
        replace=True,
    )


def redraft_noted(db: Session, piece, note: str) -> None:
    record(
        db,
        REDRAFT_NOTE,
        "piece",
        piece.id,
        model=piece.drafted_by,
        place=piece.channel,
        value={"format": piece.format, "note": note},
    )


def suggestion_decided(db: Session, item, decision: str) -> None:
    record(
        db,
        SUGGESTION,
        "suggestion",
        item.id,
        model=item.model,
        place="suggest",
        value={"decision": decision, "kind": item.kind, "title": item.title, "reason": item.reason},
    )


def idea_dropped(db: Session, idea, reason: str, model: str) -> None:
    """An Idea dropped on Deciding, with the Author's line on why: material for the
    Suggestion run's Lessons. `model` is the Model that suggested it, if one did."""
    record(
        db,
        DROP,
        "idea",
        idea.id,
        model=model,
        place="suggest",
        value={"title": idea.title, "note": idea.note[:600], "reason": reason,
               "suggested": bool(model)},
    )  # fmt: skip


def verdict_corrected(db: Session, verdict, result: dict, value: int | None) -> None:
    if value is None:
        forget(db, CORRECTION, "verdict", verdict.id, result["key"])
        return
    judged = result["percent"] if result["kind"] == "percent" else result["level"]
    record(
        db,
        CORRECTION,
        "verdict",
        verdict.id,
        sub=result["key"],
        model=verdict.model,
        place="judge",
        value={
            "criterion": result["key"],
            "kind": result["kind"],
            "judged": judged,
            "corrected": value,
            "sure": result["sure"],
            "confidence": result["confidence"],
        },
        replace=True,
    )
