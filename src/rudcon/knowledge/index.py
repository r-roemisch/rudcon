"""The word index and the meaning index, and search over both.

Search by words uses SQLite FTS5 (ranked by BM25) over each passage and the title and
headings it sits under; it works from the first document on and needs no key. Search by
meaning compares vectors in a sqlite-vec table in the same file. `fuse` merges the two by
reciprocal rank. Lifted from the first Rudcon and narrowed to Subjects.

The Archive's texts sit in the same index under a place of their own, ARCHIVE, instead of
a Subject: the Author's published work belongs to no one Subject, so every Subject's search
takes it in (docs/SPEC.md, section 6.7).
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

import sqlite_vec
from sqlalchemy import delete, select, text, update
from sqlalchemy.orm import Session

from rudcon import settings_store
from rudcon.db import vec_available
from rudcon.knowledge.text import PassageDraft
from rudcon.tables import Passage

log = logging.getLogger("rudcon.index")

DOCUMENT = "document"
CORE_TEXT = "core_text"  # an archived Idea's Core text
PIECE = "piece"  # a published Piece
# Where the Archive's passages sit instead of a Subject. Subjects are numbered from 1.
ARCHIVE = 0
VEC_TABLE = "passage_vec"
VECTORS_KEY = "vectors"
# Snippet delimiters. They are control characters that cleaned text never contains, so the
# screens can mark matches without ever treating fetched text as markup.
MARK_OPEN, MARK_CLOSE = "\x02", "\x03"
MAX_NEIGHBOURS = 4096  # sqlite-vec's limit for one query


@dataclass(slots=True)
class Hit:
    passage_id: int
    source_kind: str
    source_id: int
    snippet: str
    score: float
    found_by: set[str] = field(default_factory=set)
    # How close in meaning the passage is to the question: 1 minus the cosine distance, so 1
    # is the same meaning and 0 none in common. The best over every search by meaning that
    # found it; None when only words found it. `fuse` keeps it: its own score says where a
    # passage stands among the others, not how good the match is.
    meaning: float | None = None


# ── Writing ───────────────────────────────────────────────────────────────────────────


def index_passages(
    db: Session,
    *,
    source_kind: str,
    source_id: int,
    subject_id: int,
    mine: bool,
    title: str,
    drafts: list[PassageDraft],
) -> int:
    """Put a source's passages into the word index. Returns how many there are."""
    remove_passages(db, source_kind, source_id)
    for ordinal, draft in enumerate(drafts):
        passage = Passage(
            source_kind=source_kind,
            source_id=source_id,
            subject_id=subject_id,
            mine=mine,
            ordinal=ordinal,
            text=draft.text,
            heading=draft.heading,
            page=draft.page,
            embedded=False,
        )
        db.add(passage)
        db.flush()
        db.execute(
            text("INSERT INTO passage_fts(rowid, text, context) VALUES (:id, :text, :context)"),
            {"id": passage.id, "text": draft.text, "context": f"{title} {draft.heading}".strip()},
        )
    return len(drafts)


def _ids(db: Session, source_kind: str, source_id: int) -> list[int]:
    return list(
        db.scalars(
            select(Passage.id).where(
                Passage.source_kind == source_kind, Passage.source_id == source_id
            )
        )
    )


def _in_chunks(ids: list[int], size: int = 500):
    for start in range(0, len(ids), size):
        yield ",".join(str(int(i)) for i in ids[start : start + size])


def remove_passages(db: Session, source_kind: str, source_id: int) -> None:
    ids = _ids(db, source_kind, source_id)
    has_vectors = vector_state(db) is not None
    for chunk in _in_chunks(ids):
        db.execute(text(f"DELETE FROM passage_fts WHERE rowid IN ({chunk})"))
        if has_vectors:
            db.execute(text(f"DELETE FROM {VEC_TABLE} WHERE rowid IN ({chunk})"))
    db.execute(
        delete(Passage).where(Passage.source_kind == source_kind, Passage.source_id == source_id)
    )


def set_mine(db: Session, source_kind: str, source_id: int, mine: bool) -> None:
    """A source's mark changed: file its passages and vectors accordingly."""
    db.execute(
        update(Passage)
        .where(Passage.source_kind == source_kind, Passage.source_id == source_id)
        .values(mine=mine)
    )
    if vector_state(db) is None:
        return
    for chunk in _in_chunks(_ids(db, source_kind, source_id)):
        db.execute(text(f"UPDATE {VEC_TABLE} SET mine = {int(mine)} WHERE rowid IN ({chunk})"))


def counts(db: Session, source_kind: str, source_id: int) -> tuple[int, int]:
    """(passages, passages with a vector) of one source."""
    rows = db.execute(
        select(Passage.embedded).where(
            Passage.source_kind == source_kind, Passage.source_id == source_id
        )
    ).all()
    return len(rows), sum(1 for row in rows if row.embedded)


def unembedded(
    db: Session, *, source_kind: str, source_ids: list[int]
) -> list[tuple[int, str, str]]:
    """(passage id, text, heading) of the given sources' passages that have no vector."""
    if not source_ids:
        return []
    rows = db.execute(
        select(Passage.id, Passage.text, Passage.heading)
        .where(
            Passage.source_kind == source_kind,
            Passage.source_id.in_(source_ids),
            Passage.embedded.is_(False),
        )
        .order_by(Passage.id)
    ).all()
    return [(row.id, row.text, row.heading) for row in rows]


def unembedded_in(db: Session, subject_id: int) -> list[tuple[int, str, str]]:
    """(passage id, text, heading) of every passage in one place that has no vector."""
    rows = db.execute(
        select(Passage.id, Passage.text, Passage.heading)
        .where(Passage.subject_id == subject_id, Passage.embedded.is_(False))
        .order_by(Passage.id)
    ).all()
    return [(row.id, row.text, row.heading) for row in rows]


def embedding_input(text_: str, heading: str) -> str:
    """What is turned into a vector: the passage, under its headings."""
    return f"{heading}\n{text_}" if heading else text_


# ── The meaning index ─────────────────────────────────────────────────────────────────


def vector_state(db: Session) -> dict | None:
    """Which embedding Model the meaning index was built with, or None if there is none."""
    if not vec_available():
        return None
    return settings_store.get(db, VECTORS_KEY)


def reset_vectors(db: Session) -> None:
    """Empty the meaning index. Every passage waits for a vector again."""
    if vec_available():
        db.execute(text(f"DROP TABLE IF EXISTS {VEC_TABLE}"))
    db.execute(update(Passage).values(embedded=False))
    settings_store.put(db, VECTORS_KEY, None)


def _ensure_vectors(db: Session, model: str, dimensions: int) -> None:
    """Make the vector table for this Model. Vectors of another Model or length cannot be
    compared with these, so an index built with one is emptied."""
    state = vector_state(db)
    if state and (state.get("model") != model or state.get("dimensions") != dimensions):
        log.info("the embedding Model changed to %s; the meaning index starts again", model)
        reset_vectors(db)
        state = None
    if state is None:
        db.execute(
            text(
                f"CREATE VIRTUAL TABLE IF NOT EXISTS {VEC_TABLE} USING vec0("
                f"embedding float[{int(dimensions)}] distance_metric=cosine, "
                "subject_id integer, mine integer)"
            )
        )
        settings_store.put(db, VECTORS_KEY, {"model": model, "dimensions": dimensions})


def store_vectors(
    db: Session, model: str, rows: list[tuple[int, str, str]], vectors: list[list[float]]
) -> int:
    """File the vectors made for these passages. Returns how many were stored. A passage
    removed or changed while its vector was being made is skipped."""
    if not rows:
        return 0
    _ensure_vectors(db, model, len(vectors[0]))
    stored = 0
    for (passage_id, text_, _heading), vector in zip(rows, vectors, strict=True):
        passage = db.get(Passage, passage_id)
        if passage is None or passage.text != text_ or passage.embedded:
            continue
        db.execute(text(f"DELETE FROM {VEC_TABLE} WHERE rowid = :id"), {"id": passage_id})
        db.execute(
            text(
                f"INSERT INTO {VEC_TABLE}(rowid, embedding, subject_id, mine) "
                "VALUES (:id, :vector, :subject, :mine)"
            ),
            {
                "id": passage_id,
                "vector": sqlite_vec.serialize_float32(vector),
                "subject": passage.subject_id,
                "mine": int(passage.mine),
            },
        )
        passage.embedded = True
        stored += 1
    return stored


# ── Search ────────────────────────────────────────────────────────────────────────────


# Words that say nothing about what a passage is about. Searching by them would find
# passages that share only "a" or "into" with the question.
STOPWORDS = frozenset(
    "a an the and or nor of to in on at by for with from into onto as is are was were be been "
    "being am it its this that these those there their theirs they them we our ours us you "
    "your yours i me my he she his her him not no do does did doing can could would should may "
    "might will shall must what which who whom whose when where why how than then so if but "
    "about over under up down out off very just also too any all some each such only own same "
    "has have had having".split()
)


def _terms(query: str) -> list[str]:
    """The words of a query worth searching by. A query of nothing but common words keeps
    them, so it still finds something."""
    terms = re.findall(r"[\w][\w.\-]*", query, flags=re.UNICODE)
    meaningful = [term for term in terms if term.lower() not in STOPWORDS]
    return (meaningful or terms)[:24]


def _match_expression(query: str, joiner: str) -> str:
    """An FTS5 expression from free text. Every term is quoted, so no input is syntax."""
    return joiner.join('"{}"'.format(term.replace('"', "")) for term in _terms(query))


def word_search(
    db: Session, query: str, *, subject_id: int, mine: bool | None = None, limit: int = 20
) -> list[Hit]:
    """Passages with all the query's words, or failing that any of them, best first. A
    Subject's search takes in the Archive too."""
    condition = "" if mine is None else "AND p.mine = :mine "
    for joiner in (" ", " OR "):
        expression = _match_expression(query, joiner)
        if not expression:
            return []
        rows = db.execute(
            text(
                "SELECT p.id, p.source_kind, p.source_id, "
                "snippet(passage_fts, 0, :open, :close, '…', 32) AS snippet, "
                "bm25(passage_fts, 1.0, 0.5) AS rank "
                "FROM passage_fts JOIN passage p ON p.id = passage_fts.rowid "
                "WHERE passage_fts MATCH :expr AND p.subject_id IN (:subject, :archive) "
                + condition
                + "ORDER BY rank LIMIT :limit"
            ),
            {
                "expr": expression,
                "open": MARK_OPEN,
                "close": MARK_CLOSE,
                "subject": subject_id,
                "archive": ARCHIVE,
                "mine": int(bool(mine)),
                "limit": limit,
            },
        ).all()
        if rows:
            # bm25() is lower for better matches; flip it so a higher score is better.
            return [
                Hit(r.id, r.source_kind, r.source_id, r.snippet, -float(r.rank), {"words"})
                for r in rows
            ]
    return []


def meaning_search(
    db: Session,
    vector: list[float],
    *,
    model: str,
    subject_id: int,
    mine: bool | None = None,
    limit: int = 20,
) -> list[Hit]:
    """The passages closest in meaning to the query vector, in the Subject and the Archive.
    Empty when the meaning index was built with another Model, or has none."""
    state = vector_state(db)
    if state is None or state.get("model") != model or state.get("dimensions") != len(vector):
        return []
    conditions = ["embedding MATCH :vector", "k = :k", "subject_id IN (:subject, :archive)"]
    if mine is not None:
        conditions.append("mine = :mine")
    rows = db.execute(
        text(f"SELECT rowid, distance FROM {VEC_TABLE} WHERE " + " AND ".join(conditions)),
        {
            "vector": sqlite_vec.serialize_float32(vector),
            "k": min(MAX_NEIGHBOURS, limit),
            "subject": subject_id,
            "archive": ARCHIVE,
            "mine": int(bool(mine)),
        },
    ).all()
    hits = []
    for passage_id, distance in rows:
        passage = db.get(Passage, passage_id)
        if passage is None:
            continue
        snippet = passage.text if len(passage.text) <= 280 else passage.text[:279].rstrip() + "…"
        hits.append(
            Hit(
                passage.id,
                passage.source_kind,
                passage.source_id,
                snippet,
                1.0 - distance,
                {"meaning"},
                1.0 - distance,
            )  # fmt: skip
        )
    return hits


def fuse(*ranked: list[Hit], limit: int = 20) -> list[Hit]:
    """Merge ranked lists by reciprocal rank. A passage found both ways keeps the word
    search's snippet, which marks the matching words, and its best match by meaning."""
    merged: dict[int, tuple[float, Hit]] = {}
    for hits in ranked:
        for position, hit in enumerate(hits):
            score, kept = merged.get(hit.passage_id, (0.0, hit))
            kept.found_by |= hit.found_by
            if hit.meaning is not None and (kept.meaning is None or hit.meaning > kept.meaning):
                kept.meaning = hit.meaning
            merged[hit.passage_id] = (score + 1.0 / (60 + position), kept)
    ordered = sorted(merged.values(), key=lambda pair: pair[0], reverse=True)
    for score, hit in ordered:
        hit.score = score
    return [hit for _score, hit in ordered[:limit]]
