"""Reading the copy for the Golden set: its Subjects, documents and passages, and how the
cases are spread over them. Plain code; no Model is involved."""

from __future__ import annotations

import random
from datetime import datetime

from sqlalchemy import select

from rudcon.db import session_scope
from rudcon.tables import Document, Passage, Subject

# The threefold Knowledge base was added on 22 November 2026 (docs/SPEC.md, section 17):
# documents added since then count as new ones.
NEW_SINCE = datetime(2026, 11, 22)

# ── Reading the copy ──────────────────────────────────────────────────────────────────


def subject_rows() -> list[dict]:
    with session_scope() as db:
        return [
            {"id": s.id, "name": s.name, "covers": s.description}
            for s in db.scalars(select(Subject).order_by(Subject.id))
        ]


def documents(subject_id: int | None = None) -> list[dict]:
    with session_scope() as db:
        query = select(
            Document.id,
            Document.subject_id,
            Document.title,
            Document.url,
            Document.created_at,
            Document.kind,
        ).order_by(Document.id)
        if subject_id is not None:
            query = query.where(Document.subject_id == subject_id)
        return [
            {
                "id": r.id,
                "subject_id": r.subject_id,
                "title": r.title,
                "url": r.url,
                "added": "new" if r.created_at >= NEW_SINCE else "old",
                "kind": r.kind,
            }
            for r in db.execute(query)
        ]


def passages_of(document_id: int) -> list[dict]:
    with session_scope() as db:
        rows = db.scalars(
            select(Passage)
            .where(Passage.source_kind == "document", Passage.source_id == document_id)
            .order_by(Passage.ordinal)
        ).all()
        return [
            {"id": p.id, "ordinal": p.ordinal, "text": p.text, "heading": p.heading} for p in rows
        ]


def spread(per_subject: dict[int, int], rng: random.Random) -> dict[int, list[dict]]:
    """For each Subject, its documents in the order to use them: new and old in turn, each
    group shuffled, so questions come from many documents of both kinds."""
    order = {}
    for subject_id in per_subject:
        docs = documents(subject_id)
        new = [d for d in docs if d["added"] == "new"]
        old = [d for d in docs if d["added"] == "old"]
        rng.shuffle(new)
        rng.shuffle(old)
        mixed = []
        for i in range(max(len(new), len(old))):
            mixed += [d for d in (new[i : i + 1] + old[i : i + 1])]
        order[subject_id] = mixed
    return order


def share_out(total: int, subjects: list[dict]) -> dict[int, int]:
    """`total` cases spread over the Subjects as evenly as possible."""
    counts = {s["id"]: total // len(subjects) for s in subjects}
    for s in subjects[: total % len(subjects)]:
        counts[s["id"]] += 1
    return {k: v for k, v in counts.items() if v}
