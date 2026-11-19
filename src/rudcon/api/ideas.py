"""Ideas: captured, listed, changed, closed, discarded (docs/SPEC.md, section 4.2).

An Idea is open until the Author closes it. A discarded Idea can be restored, or deleted for
good. Capturing takes one line: any web address in it becomes one of the Idea's links.
"""

from __future__ import annotations

import re
from urllib.parse import urlsplit

from fastapi import APIRouter, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from rudcon import feedback
from rudcon.db import Database
from rudcon.errors import RudconError
from rudcon.knowledge.service import NotFound, subject_or_404
from rudcon.tables import (
    CLOSED,
    DISCARDED,
    IDEA_STATUSES,
    OPEN,
    ChatMessage,
    CoreText,
    CouncilRound,
    Idea,
    IdeaLink,
    Piece,
    utcnow,
)

router = APIRouter(prefix="/api/ideas")

MAX_LINKS = 10
# A web address in running text: it does not end in the punctuation that follows it.
_URL = re.compile(r"https?://[^\s<>\"']*[^\s<>\"'.,;:!?)]", re.IGNORECASE)

# Which status may follow which, and the word for the change.
_MOVES = {
    (OPEN, CLOSED): "close",
    (CLOSED, OPEN): "reopen",
    (OPEN, DISCARDED): "discard",
    (DISCARDED, OPEN): "restore",
}


class LinkIn(BaseModel):
    url: str = Field(max_length=2000)
    title: str = Field("", max_length=300)


class IdeaIn(BaseModel):
    title: str = Field(max_length=2000)
    note: str = Field("", max_length=100_000)
    subject_id: int | None = None
    links: list[LinkIn] = Field(default_factory=list)


class IdeaChange(BaseModel):
    title: str | None = Field(None, max_length=300)
    note: str | None = Field(None, max_length=100_000)
    subject_id: int | None = None
    links: list[LinkIn] | None = None
    status: str | None = None


def _invalid(message: str) -> RudconError:
    return RudconError(message, code="invalid_input", status=422)


def _checked_url(url: str) -> str:
    url = url.strip().rstrip(".,;:!?)")
    parts = urlsplit(url)
    if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
        raise _invalid(f"“{url[:80]}” is not a web address. Links start with http:// or https://.")
    return url


def _links(given: list[LinkIn]) -> list[IdeaLink]:
    if len(given) > MAX_LINKS:
        raise _invalid(f"An Idea can have up to {MAX_LINKS} links.")
    seen: set[str] = set()
    links = []
    for link in given:
        url = _checked_url(link.url)
        if url in seen:
            continue
        seen.add(url)
        links.append(IdeaLink(position=len(links), url=url, title=" ".join(link.title.split())))
    return links


def _title(text: str) -> str:
    title = " ".join(text.split())
    if not title:
        raise _invalid("Write a few words for the Idea.")
    if len(title) > 300:
        raise _invalid("Keep the Idea to 300 characters; put the rest in its note.")
    return title


def _subject_id(db: Session, subject_id: int | None) -> int | None:
    if subject_id is None:
        return None
    try:
        return subject_or_404(db, subject_id).id
    except NotFound as exc:
        raise _invalid("That Subject does not exist. It may have been removed.") from exc


def idea_or_404(db: Session, idea_id: int) -> Idea:
    idea = db.get(Idea, idea_id)
    if idea is None:
        raise NotFound("That Idea does not exist. It may have been deleted.")
    return idea


def _core_status(db: Session, idea_id: int) -> str | None:
    return db.scalar(select(CoreText.status).where(CoreText.idea_id == idea_id))


def view(idea: Idea, core_status: str | None = None) -> dict:
    """An Idea as the screens see it. `core_status` is its Core text's status, or None when
    it has none yet."""
    return {
        "id": idea.id,
        "title": idea.title,
        "note": idea.note,
        "subject_id": idea.subject_id,
        "status": idea.status,
        "links": [{"url": link.url, "title": link.title} for link in idea.links],
        "core_text": core_status,
        "created_at": idea.created_at.isoformat(timespec="seconds") + "Z",
        "updated_at": idea.updated_at.isoformat(timespec="seconds") + "Z",
    }


@router.get("")
def list_ideas(db: Database, status: str = OPEN, subject_id: int | None = None) -> dict:
    if status not in IDEA_STATUSES:
        raise _invalid(f"Status is one of {', '.join(IDEA_STATUSES)}.")
    query = select(Idea).where(Idea.status == status)
    counting = select(Idea.status, func.count()).group_by(Idea.status)
    if subject_id is not None:
        query = query.where(Idea.subject_id == subject_id)
        counting = counting.where(Idea.subject_id == subject_id)
    ideas = db.scalars(query.order_by(Idea.updated_at.desc(), Idea.id.desc())).all()
    counts = {key: 0 for key in IDEA_STATUSES} | dict(db.execute(counting).all())
    cores = dict(db.execute(select(CoreText.idea_id, CoreText.status)).all())
    return {"ideas": [view(idea, cores.get(idea.id)) for idea in ideas], "counts": counts}


@router.post("", status_code=201)
def capture(body: IdeaIn, db: Database) -> dict:
    """Capture an Idea. Web addresses written into the title become links."""
    found = [LinkIn(url=url) for url in _URL.findall(body.title)]
    if found:
        # Drop the addresses, and the space they leave before punctuation.
        title = _title(re.sub(r"\s+([,.;:!?])", r"\1", _URL.sub(" ", body.title)))
    else:
        title = _title(body.title)
    idea = Idea(
        title=title,
        note=body.note.strip(),
        subject_id=_subject_id(db, body.subject_id),
        status=OPEN,
        links=_links([*body.links, *found]),
    )
    db.add(idea)
    db.flush()
    return view(idea, None)


@router.patch("/{idea_id}")
def change(idea_id: int, body: IdeaChange, db: Database) -> dict:
    idea = idea_or_404(db, idea_id)
    given = body.model_fields_set
    if "title" in given and body.title is not None:
        idea.title = _title(body.title)
    if "note" in given and body.note is not None:
        idea.note = body.note.strip()
    if "subject_id" in given:
        idea.subject_id = _subject_id(db, body.subject_id)
    if "links" in given and body.links is not None:
        idea.links = _links(body.links)
    if "status" in given and body.status is not None and body.status != idea.status:
        if body.status not in IDEA_STATUSES:
            raise _invalid(f"Status is one of {', '.join(IDEA_STATUSES)}.")
        if (idea.status, body.status) not in _MOVES:
            hint = "Reopen it first." if idea.status == CLOSED else "Restore it first."
            raise RudconError(
                f"A {idea.status} Idea cannot be {body.status} directly. {hint}",
                code="wrong_status",
                status=409,
            )
        if body.status == DISCARDED and _core_status(db, idea.id) is not None:
            raise RudconError(
                "This Idea has a Core text, so it cannot be discarded. Close it instead.",
                code="wrong_status",
                status=409,
            )
        idea.status = body.status
    idea.updated_at = utcnow()
    db.flush()
    return view(idea, _core_status(db, idea.id))


@router.delete("/{idea_id}", status_code=204)
def delete(idea_id: int, db: Database) -> Response:
    idea = idea_or_404(db, idea_id)
    if idea.status != DISCARDED:
        raise RudconError(
            "Only a discarded Idea can be deleted for good. Discard it first.",
            code="wrong_status",
            status=409,
        )
    feedback.removed(db, "idea", [idea.id])
    feedback.removed(db, "core_text", [idea.id])
    for target, table in (("piece", Piece), ("chat_message", ChatMessage),
                          ("council_round", CouncilRound)):  # fmt: skip
        ids = db.scalars(select(table.id).where(table.idea_id == idea.id)).all()
        feedback.removed(db, target, list(ids))
    db.delete(idea)
    return Response(status_code=204)
