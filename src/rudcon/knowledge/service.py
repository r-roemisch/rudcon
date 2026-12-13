"""Adding, marking, removing and searching documents in a Subject's Knowledge base.

A document is never half-added (docs/SPEC.md, section 9, rule 13):

1. It is read first, outside the database. If that fails, nothing is added.
2. The document, its original file and its passages go in together, in one transaction.
   If any part fails, none of it stays. From then on it can be found by its words.
3. Only then is it made searchable by meaning. If that fails, the document stays, records
   why, and the Author can try again. Nothing tries again on its own, because a Model is
   called only when the Author asks (docs/SPEC.md, rule 6).
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import Integer, cast, func, select, text
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from rudcon.channels import find_format
from rudcon.config import get_settings
from rudcon.db import session_scope, vec_available
from rudcon.errors import RudconError
from rudcon.knowledge import helper, index, instruction_check
from rudcon.knowledge.reading import Reading
from rudcon.knowledge.text import content_hash
from rudcon.llm import embeddings
from rudcon.llm.openrouter import NoKey
from rudcon.tables import MINE, CoreText, Document, Idea, Passage, Piece, Subject

log = logging.getLogger("rudcon.knowledge")

# Passages per embedding call: about 15,000 tokens, well inside every provider's limits.
BATCH = 64


class NotFound(RudconError):
    status = 404
    code = "not_found"


@dataclass(slots=True)
class Meaning:
    """Whether a document can be found by meaning, and if not, why."""

    ready: bool
    reason: str = ""


@dataclass(slots=True)
class SearchResult:
    hits: list[dict] = field(default_factory=list)
    # Why the search was by words only, when it was. Empty when meaning was used too.
    words_only_because: str = ""
    # The optional steps (rudcon.knowledge.helper): the other wordings searched too, whether
    # a Model put the first passages in order, and why a step was left out when it failed.
    reworded_as: list[str] = field(default_factory=list)
    reordered: bool = False
    helper_problem: str = ""


def subject_or_404(db: Session, subject_id: int) -> Subject:
    subject = db.get(Subject, subject_id)
    if subject is None:
        raise NotFound("That Subject does not exist. It may have been removed.")
    return subject


def document_or_404(db: Session, document_id: int) -> Document:
    document = db.get(Document, document_id)
    if document is None:
        raise NotFound("That document is not in the Knowledge base. It may have been removed.")
    return document


def meaning_unavailable() -> str:
    """Why search by meaning cannot work at all right now, or "" when it can."""
    if not vec_available():
        return (
            "This installation cannot store vectors (the sqlite-vec extension did not load), "
            "so search works by words only."
        )
    if not get_settings().openrouter_key:
        return NoKey("Search by meaning").message
    return ""


def _safe_name(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", Path(name).name).strip("-.")[:100] or "file"


# ── Adding ────────────────────────────────────────────────────────────────────────────


async def add_document(
    subject_id: int, reading: Reading, *, kind: str, origin: str
) -> tuple[int, Meaning]:
    """Add what was read to a Subject's Knowledge base. Returns the document's id and
    whether it can be found by meaning yet."""
    # Storing a long document's passages takes a while: in a worker thread, so that nothing
    # else waits for it.
    document_id = await run_in_threadpool(_store, subject_id, reading, kind, origin)
    log.info("added document %d to subject %d (%s)", document_id, subject_id, kind)
    return document_id, await make_searchable([document_id])


def _store(subject_id: int, reading: Reading, kind: str, origin: str) -> int:
    documents_dir = get_settings().documents_dir
    written: Path | None = None
    # Noted, never refused: a Model gets the document as material whatever it says.
    noted = instruction_check.record(reading.text)
    try:
        with session_scope() as db:
            subject = subject_or_404(db, subject_id)
            digest = content_hash(reading.text)
            same = db.scalar(
                select(Document).where(
                    Document.subject_id == subject_id, Document.content_hash == digest
                )
            )
            if same is not None:
                raise RudconError(
                    f"This is already in the {subject.name} Knowledge base, as “{same.title}”.",
                    code="duplicate",
                    status=409,
                )
            document = Document(
                subject_id=subject_id,
                kind=kind,
                media_type=reading.media_type,
                title=reading.title.strip()[:300] or "Untitled",
                origin=origin,
                url=reading.url[:2000],
                filename=reading.filename[:300],
                stored_path="",
                text=reading.text,
                content_hash=digest,
                page_count=reading.page_count,
                meaning_error="",
                instruction_like=json.dumps(noted, ensure_ascii=False),
            )
            db.add(document)
            db.flush()
            if reading.original is not None:
                relative = Path(str(subject_id)) / f"{document.id}-{_safe_name(reading.filename)}"
                written = documents_dir / relative
                written.parent.mkdir(parents=True, exist_ok=True)
                written.write_bytes(reading.original)
                document.stored_path = relative.as_posix()
            index.index_passages(
                db,
                source_kind=index.DOCUMENT,
                source_id=document.id,
                subject_id=subject_id,
                mine=origin == MINE,
                title=document.title,
                drafts=reading.drafts,
            )
            document_id = document.id
    except BaseException:
        if written is not None:
            written.unlink(missing_ok=True)
        raise
    if noted["places"]:
        log.info(
            "document %d has text that reads like an instruction to a Model (places: %d); "
            "Models get it as material only", document_id, noted["places"],
        )  # fmt: skip
    return document_id


async def embed_passages(
    pick: Callable[[Session], list[tuple[int, str, str]]], *, purpose: str
) -> str:
    """Give vectors to the passages `pick` chooses. Returns why it could not, or "".

    Shared by the Knowledge base and the Archive."""
    reason = meaning_unavailable()
    embedder = None
    if not reason:
        try:
            embedder = embeddings.get_embedder()
        except RudconError as error:
            reason = error.message
    if embedder is None:
        return reason

    rows = await run_in_threadpool(_to_embed, embedder.model, pick)
    for start in range(0, len(rows), BATCH):
        batch = rows[start : start + BATCH]
        inputs = [index.embedding_input(text_, heading) for _id, text_, heading in batch]
        try:
            vectors = await embedder.embed(inputs, purpose=purpose)
        except RudconError as error:
            return error.message
        except Exception:
            log.exception("making passages searchable by meaning failed")
            return "Search by meaning failed unexpectedly. The details are in Rudcon's log."
        await run_in_threadpool(_store_vectors, embedder.model, batch, vectors)
    return ""


def _to_embed(model: str, pick: Callable[[Session], list[tuple[int, str, str]]]) -> list:
    with session_scope() as db:
        state = index.vector_state(db)
        if state and state.get("model") != model:
            # Vectors of two Models cannot be compared: the meaning index starts again, and
            # every passage waits to be made searchable with the new Model.
            log.info("the embedding Model is now %s; the meaning index starts again", model)
            index.reset_vectors(db)
        return pick(db)


def _store_vectors(model: str, batch: list, vectors: list[list[float]]) -> None:
    with session_scope() as db:
        index.store_vectors(db, model, batch, vectors)


async def make_searchable(document_ids: list[int]) -> Meaning:
    """Give vectors to these documents' passages that have none."""
    reason = await embed_passages(
        lambda db: index.unembedded(db, source_kind=index.DOCUMENT, source_ids=document_ids),
        purpose="knowledge base",
    )
    _settle(document_ids, reason)
    return Meaning(not reason, reason)


def _settle(document_ids: list[int], reason: str) -> None:
    """Record, per document, why it is not yet searchable by meaning, or clear it."""
    with session_scope() as db:
        for document_id in document_ids:
            document = db.get(Document, document_id)
            if document is None:
                continue
            total, embedded = index.counts(db, index.DOCUMENT, document_id)
            missing = total > 0 and embedded < total
            document.meaning_error = (
                (reason or "Not yet searchable by meaning.")[:300] if missing else ""
            )


async def make_subject_searchable(subject_id: int) -> Meaning:
    with session_scope() as db:
        subject_or_404(db, subject_id)
        ids = list(db.scalars(select(Document.id).where(Document.subject_id == subject_id)))
    return await make_searchable(ids)


async def make_document_searchable(document_id: int) -> Meaning:
    with session_scope() as db:
        document_or_404(db, document_id)
    return await make_searchable([document_id])


# ── Changing and removing ─────────────────────────────────────────────────────────────


def update_document(document_id: int, *, title: str | None, origin: str | None) -> None:
    with session_scope() as db:
        document = document_or_404(db, document_id)
        if origin is not None and origin != document.origin:
            document.origin = origin
            index.set_mine(db, index.DOCUMENT, document_id, origin == MINE)
        if title is not None and title.strip() and title.strip() != document.title:
            document.title = title.strip()[:300]
            # The word index finds a passage by its document's title too.
            passages = db.execute(
                select(Passage.id, Passage.heading).where(
                    Passage.source_kind == index.DOCUMENT, Passage.source_id == document_id
                )
            ).all()
            for passage in passages:
                db.execute(
                    text("UPDATE passage_fts SET context = :context WHERE rowid = :id"),
                    {"context": f"{document.title} {passage.heading}".strip(), "id": passage.id},
                )


def remove_document(document_id: int) -> None:
    documents_dir = get_settings().documents_dir.resolve()
    with session_scope() as db:
        document = document_or_404(db, document_id)
        stored = document.stored_path
        index.remove_passages(db, index.DOCUMENT, document_id)
        db.delete(document)
    if stored:
        original = (documents_dir / stored).resolve()
        if original.is_relative_to(documents_dir):
            original.unlink(missing_ok=True)
    log.info("removed document %d", document_id)


# ── Reading back ──────────────────────────────────────────────────────────────────────


def _counts(counted: tuple[int, int], current: bool) -> tuple[int, int]:
    total, embedded = counted
    return total, embedded if current else 0


def _summary(row, total: int, embedded: int) -> dict:
    return {
        "id": row.id,
        "subject_id": row.subject_id,
        "kind": row.kind,
        "media_type": row.media_type,
        "title": row.title,
        "origin": row.origin,
        "url": row.url,
        "filename": row.filename,
        "page_count": row.page_count,
        "chars": int(row.chars or 0),
        "passages": total,
        "searchable_by_meaning": total > 0 and embedded == total,
        "meaning_error": row.meaning_error if total > embedded else "",
        "created_at": row.created_at.isoformat(timespec="seconds") + "Z",
    }


_SUMMARY_COLUMNS = (
    Document.id, Document.subject_id, Document.kind, Document.media_type, Document.title,
    Document.origin, Document.url, Document.filename, Document.page_count,
    Document.meaning_error, Document.created_at, func.length(Document.text).label("chars"),
)  # fmt: skip


def _index_is_current(db: Session) -> bool:
    """Whether the meaning index was made with the embedding Model in use now. When it was
    not, no document counts as searchable by meaning until it is made so again."""
    state = index.vector_state(db)
    return state is None or state.get("model") == embeddings.current_model()


def list_documents(subject_id: int) -> list[dict]:
    with session_scope() as db:
        subject_or_404(db, subject_id)
        current = _index_is_current(db)
        counted = {
            row.source_id: (int(row.total), int(row.embedded or 0))
            for row in db.execute(
                select(
                    Passage.source_id,
                    func.count().label("total"),
                    func.sum(cast(Passage.embedded, Integer)).label("embedded"),
                )
                .where(Passage.source_kind == index.DOCUMENT, Passage.subject_id == subject_id)
                .group_by(Passage.source_id)
            )
        }
        rows = db.execute(
            select(*_SUMMARY_COLUMNS)
            .where(Document.subject_id == subject_id)
            .order_by(Document.created_at.desc(), Document.id.desc())
        ).all()
        return [_summary(row, *_counts(counted.get(row.id, (0, 0)), current)) for row in rows]


def document_summary(document_id: int) -> dict:
    with session_scope() as db:
        row = db.execute(select(*_SUMMARY_COLUMNS).where(Document.id == document_id)).one_or_none()
        if row is None:
            raise NotFound("That document is not in the Knowledge base. It may have been removed.")
        return _summary(
            row, *_counts(index.counts(db, index.DOCUMENT, document_id), _index_is_current(db))
        )


def document_with_text(document_id: int) -> dict:
    summary = document_summary(document_id)
    with session_scope() as db:
        document = document_or_404(db, document_id)
        summary["text"] = document.text
        summary["subject_name"] = document.subject.name
        if not document.instruction_like:  # added before the check existed
            document.instruction_like = json.dumps(
                instruction_check.record(document.text), ensure_ascii=False
            )
        summary["instruction_like"] = json.loads(document.instruction_like)
    return summary


# ── Search ────────────────────────────────────────────────────────────────────────────


def _source(db: Session, passage: Passage) -> dict | None:
    """What a found passage belongs to: a document, or a text in the Archive. None when
    that is gone."""
    if passage.source_kind == index.DOCUMENT:
        document = db.get(Document, passage.source_id)
        if document is None:
            return None
        return {
            "kind": "document",
            "document_id": document.id,
            "idea_id": None,
            "title": document.title,
            "where": "",
            "origin": document.origin,
            "url": document.url,
        }
    if passage.source_kind == index.PIECE:
        piece = db.get(Piece, passage.source_id)
        idea = db.get(Idea, piece.idea_id) if piece else None
        found = find_format(piece.channel, piece.format) if piece else None
        if piece is None or idea is None or found is None:
            return None
        channel, fmt = found
        where = f"{channel.name}, {fmt.name}"
        url = piece.url or ""
    elif passage.source_kind == index.CORE_TEXT:
        core = db.get(CoreText, passage.source_id)
        idea = db.get(Idea, core.idea_id) if core else None
        if idea is None:
            return None
        where, url = "Core text", ""
    else:
        return None
    return {
        "kind": passage.source_kind,
        "document_id": None,
        "idea_id": idea.id,
        "title": idea.title,
        "where": where,
        "origin": MINE,
        "url": url,
    }


async def search(
    subject_id: int,
    query: str,
    *,
    mine: bool | None,
    limit: int = 20,
    by: str = "both",
    reword: bool | None = None,
    reorder: bool | None = None,
) -> SearchResult:
    """Search one Subject's Knowledge base, and the Archive with it, by words, and by
    meaning where it can. `by` narrows it to "words" or "meaning" alone. `reword` and
    `reorder` switch the two optional steps of rudcon.knowledge.helper on or off for this
    search; left out, the settings in .env decide."""
    query = " ".join(query.split())[:500]
    settings = get_settings()
    reword = settings.search_reword if reword is None else reword
    reorder = settings.search_reorder if reorder is None else reorder
    with session_scope() as db:
        subject_or_404(db, subject_id)
        if not query:
            return SearchResult()
        state = index.vector_state(db)

    result = SearchResult()
    wordings = [query]
    if reword:
        try:
            result.reworded_as = await helper.reword(query)
            wordings += result.reworded_as
        except (RudconError, ValueError) as error:
            result.helper_problem = f"The search was not reworded: {_why(error)}"

    # One ranked list per wording and way. The lists by words come first: a passage found
    # both ways keeps the word search's snippet.
    ranked: list[list[index.Hit]] = []
    if by != "meaning":
        with session_scope() as db:
            ranked += [
                index.word_search(db, wording, subject_id=subject_id, mine=mine, limit=limit)
                for wording in wordings
            ]
    because = "" if by != "words" else "Only a search by words was asked for."
    if by != "words":
        because = meaning_unavailable()
        if not because and state is None:
            because = "No document is searchable by meaning yet."
    if by != "words" and not because:
        try:
            embedder = embeddings.get_embedder()
            if state.get("model") != embedder.model:
                because = (
                    "The embedding Model has changed since the documents were made searchable "
                    "by meaning. Make them searchable again on this page."
                )
            else:
                vectors = await embedder.embed(wordings, purpose="search")
                with session_scope() as db:
                    ranked += [
                        index.meaning_search(
                            db, vector, model=embedder.model, subject_id=subject_id, mine=mine,
                            limit=limit if by == "meaning" else min(limit, 10),
                        )
                        for vector in vectors
                    ]  # fmt: skip
        except RudconError as error:
            because = error.message
    result.words_only_because = because

    hits = index.fuse(*ranked, limit=limit)
    described = []
    texts: dict[int, str] = {}
    with session_scope() as db:
        for hit in hits:
            passage = db.get(Passage, hit.passage_id)
            found = _source(db, passage) if passage else None
            if found is None:
                continue
            texts[passage.id] = passage.text
            described.append(
                {
                    **found,
                    "passage_id": passage.id,
                    "heading": passage.heading,
                    "page": passage.page,
                    "snippet": hit.snippet,
                    "found_by": sorted(hit.found_by),
                    # How close in meaning, from the search by meaning; None without one.
                    "meaning_score": None if hit.meaning is None else round(hit.meaning, 4),
                }
            )
    if reorder and len(described) > 1:
        first = described[: helper.REORDER_FIRST]
        try:
            order = await helper.reorder(
                query, [(hit["title"], texts[hit["passage_id"]]) for hit in first]
            )
            left_out = [n for n in range(len(first)) if n not in order]
            described = [first[n] for n in order + left_out] + described[len(first) :]
            result.reordered = True
        except (RudconError, ValueError) as error:
            problem = f"The passages were not put in order: {_why(error)}"
            result.helper_problem = " ".join(filter(None, [result.helper_problem, problem]))
    if result.helper_problem:
        log.info("search went on without a step: %s", result.helper_problem)
    result.hits = described
    return result


def _why(error: Exception) -> str:
    return (
        error.message
        if isinstance(error, RudconError)
        else f"the Model's answer was unusable ({error})."
    )
