"""The Archive: published Pieces, grouped by Idea, each group with its Core text (CONTEXT.md;
docs/SPEC.md, section 4.6).

A Piece enters the Archive when it is marked published. Its text and the Core text it was
made from then go into the search index, in the Archive's own place (index.ARCHIVE), which
every Subject's search takes in. They are made searchable by meaning at once where that
works. Where it does not, they are still found by their words, the reason is kept, and the
Archive page offers to try again.

The Core text is taken into the index each time a Piece is published from it, so the index
follows the version that was last published from.
"""

from __future__ import annotations

import logging

from sqlalchemy import Integer, cast, func, select
from sqlalchemy.orm import Session

from rudcon import pieces, settings_store
from rudcon.channels import CHANNELS
from rudcon.db import session_scope
from rudcon.knowledge import index
from rudcon.knowledge.service import Meaning, embed_passages, meaning_unavailable
from rudcon.knowledge.text import passage_drafts
from rudcon.llm import embeddings
from rudcon.tables import PUBLISHED, CoreText, Idea, Passage, Piece, Subject

log = logging.getLogger("rudcon.archive")

# Why the Archive's texts could not be made searchable by meaning last time, or "".
REASON_KEY = "archive_meaning_error"


def shown_text(piece: Piece) -> str:
    """A published Piece as the Archive shows and indexes it: the parts the Model wrote and
    the Author fine-tuned. A Blog post's text is left out, because it is the Core text."""
    _channel, fmt = pieces.channel_format(piece)
    fields = pieces.fields_of(piece)
    own = {part.key: fields.get(part.key) for part in fmt.parts if part.by_model}
    return pieces.render(fmt, own)


def _index(db: Session, kind: str, source_id: int, *, title: str, body: str) -> None:
    """Put one text into the Archive's place in the index, unless it is there already."""
    drafts = passage_drafts(body)
    stored = db.scalars(
        select(Passage.text)
        .where(Passage.source_kind == kind, Passage.source_id == source_id)
        .order_by(Passage.ordinal)
    ).all()
    if list(stored) == [draft.text for draft in drafts]:
        return
    index.index_passages(
        db, source_kind=kind, source_id=source_id, subject_id=index.ARCHIVE, mine=True,
        title=title, drafts=drafts,
    )  # fmt: skip


def index_published(db: Session, piece: Piece) -> None:
    """Take a just-published Piece, and its Core text, into the search index."""
    idea = db.get(Idea, piece.idea_id)
    core = db.scalar(select(CoreText).where(CoreText.idea_id == piece.idea_id))
    title = idea.title if idea else ""
    _index(db, index.PIECE, piece.id, title=title, body=shown_text(piece))
    if core is not None:
        _index(db, index.CORE_TEXT, core.id, title=title, body=core.text)


def index_missing() -> int:
    """Take into the index every published Piece that is not in it, a safety net that costs
    nothing when there is none. By words only; the Archive page offers search by meaning.
    Returns how many were taken in. Run at start-up."""
    with session_scope() as db:
        indexed = set(
            db.scalars(select(Passage.source_id).where(Passage.source_kind == index.PIECE))
        )
        missing = [
            piece
            for piece in db.scalars(select(Piece).where(Piece.status == PUBLISHED))
            if piece.id not in indexed and shown_text(piece).strip()
        ]
        for piece in missing:
            index_published(db, piece)
    if missing:
        log.info("took %d published Pieces into the Archive's search index", len(missing))
    return len(missing)


async def make_searchable() -> Meaning:
    """Give vectors to the Archive's passages that have none. Never raises: a failure is
    kept and shown on the Archive page."""
    reason = await embed_passages(
        lambda db: index.unembedded_in(db, index.ARCHIVE), purpose="archive"
    )
    with session_scope() as db:
        settings_store.put(db, REASON_KEY, reason or None)
    if reason:
        log.info("the Archive is searchable by words only: %s", reason)
    return Meaning(not reason, reason)


def _search_state(db: Session) -> dict:
    """How much of the Archive search can find, and why not more."""
    total, embedded = db.execute(
        select(func.count(), func.sum(cast(Passage.embedded, Integer))).where(
            Passage.subject_id == index.ARCHIVE
        )
    ).one()
    total, embedded = int(total or 0), int(embedded or 0)
    state = index.vector_state(db)
    if state is not None and state.get("model") != embeddings.current_model():
        embedded = 0  # made with another embedding Model: they no longer count
    waiting = total - embedded
    reason = ""
    if waiting:
        reason = (
            meaning_unavailable()
            or settings_store.get(db, REASON_KEY)
            or "They were published before search by meaning could reach them."
        )
    return {"passages": total, "words_only": waiting, "reason": reason}


def view(db: Session, channel: str | None = None) -> dict:
    """The Archive, newest first, optionally only one Channel's Pieces."""
    published = db.scalars(
        select(Piece)
        .where(Piece.status == PUBLISHED)
        .order_by(Piece.published_at.desc(), Piece.id.desc())
    ).all()
    counts = {"all": len(published), **{c.key: 0 for c in CHANNELS}}
    for piece in published:
        counts[piece.channel] = counts.get(piece.channel, 0) + 1

    groups: dict[int, dict] = {}
    for piece in published:
        if channel and piece.channel != channel:
            continue
        group = groups.get(piece.idea_id)
        if group is None:
            idea = db.get(Idea, piece.idea_id)
            core = db.scalar(select(CoreText).where(CoreText.idea_id == piece.idea_id))
            subject = db.get(Subject, idea.subject_id) if idea and idea.subject_id else None
            group = groups[piece.idea_id] = {
                "idea": {
                    "id": piece.idea_id,
                    "title": idea.title if idea else "",
                    "status": idea.status if idea else "",
                    "subject": subject.name if subject else "",
                },
                "core_text": {
                    "text": core.text if core else "",
                    "words": len(core.text.split()) if core else 0,
                },
                "pieces": [],
            }
        group["pieces"].append({**pieces.view(db, piece), "shown_text": shown_text(piece)})
    return {"groups": list(groups.values()), "counts": counts, "search": _search_state(db)}
