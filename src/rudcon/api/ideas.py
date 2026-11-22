"""Ideas: captured, listed, changed, decided on, closed, discarded (docs/SPEC.md, 4.2).

An Idea is open until the Author closes it. A discarded Idea can be restored, or deleted for
good. Capturing takes one line: any web address in it becomes one of the Idea's links.

An open Idea without a Core text is on one of two screens: Ideas, until the Author presses
**Decide on this**, then Deciding, until **Go** starts its Core text, **Later** sends it back,
or **Drop** discards it. One with a Core text is in the Content Workshop.
"""

from __future__ import annotations

import json
import re
from urllib.parse import urlsplit

from fastapi import APIRouter, Response
from pydantic import BaseModel, Field
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from rudcon import done_check, feedback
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
    Suggestion,
    Verdict,
    utcnow,
)

router = APIRouter(prefix="/api/ideas")

MAX_LINKS = 10
# The two screens an open Idea without a Core text can be on.
STAGES = ("new", "deciding")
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


class Dropping(BaseModel):
    reason: str = Field("", max_length=500)


class Searches(BaseModel):
    searches: list[str] = Field(default_factory=list, max_length=3)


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


def view(idea: Idea, core_status: str | None = None, *, judged: bool = False) -> dict:
    """An Idea as the screens see it. `core_status` is its Core text's status, or None when
    it has none yet; `judged` says whether the Judge has given it a Verdict."""
    return {
        "id": idea.id,
        "title": idea.title,
        "note": idea.note,
        "subject_id": idea.subject_id,
        "status": idea.status,
        "links": [{"url": link.url, "title": link.title} for link in idea.links],
        "core_text": core_status,
        "deciding_since": _iso(idea.deciding_since),
        "judged": judged,
        "done_check": json.loads(idea.done_check) if idea.done_check else None,
        "created_at": _iso(idea.created_at),
        "updated_at": _iso(idea.updated_at),
    }


def _iso(moment) -> str | None:
    return moment.isoformat(timespec="seconds") + "Z" if moment else None


def _judged(db: Session, idea_id: int) -> bool:
    found = db.scalar(
        select(Verdict.id).where(Verdict.target == "idea", Verdict.target_id == idea_id).limit(1)
    )
    return found is not None


def _detail(db: Session, idea: Idea) -> dict:
    return view(idea, _core_status(db, idea.id), judged=_judged(db, idea.id))


def _stage(stage: str):
    """Open Ideas without a Core text, on Ideas ("new") or on Deciding."""
    without_core = ~select(CoreText.id).where(CoreText.idea_id == Idea.id).exists()
    on_deciding = Idea.deciding_since.is_not(None)
    return and_(Idea.status == OPEN, without_core,
                on_deciding if stage == "deciding" else ~on_deciding)  # fmt: skip


@router.get("")
def list_ideas(
    db: Database, status: str = OPEN, subject_id: int | None = None, stage: str | None = None
) -> dict:
    """Ideas of one status, newest change first. With `stage`, only the open Ideas without a
    Core text on that screen: "new" for Ideas, "deciding" for Deciding, longest there first."""
    if status not in IDEA_STATUSES:
        raise _invalid(f"Status is one of {', '.join(IDEA_STATUSES)}.")
    if stage is not None and stage not in STAGES:
        raise _invalid(f"Stage is one of {', '.join(STAGES)}.")
    query = select(Idea).where(Idea.status == status)
    if stage is not None:
        query = select(Idea).where(_stage(stage))
    counting = select(Idea.status, func.count()).group_by(Idea.status)
    if subject_id is not None:
        query = query.where(Idea.subject_id == subject_id)
        counting = counting.where(Idea.subject_id == subject_id)
    order = (
        (Idea.deciding_since, Idea.id)
        if stage == "deciding"
        else (Idea.updated_at.desc(), Idea.id.desc())
    )
    ideas = db.scalars(query.order_by(*order)).all()
    counts = {key: 0 for key in IDEA_STATUSES} | dict(db.execute(counting).all())
    for key in STAGES:
        staged = select(func.count()).select_from(Idea).where(_stage(key))
        if subject_id is not None:
            staged = staged.where(Idea.subject_id == subject_id)
        counts[key] = int(db.scalar(staged) or 0)
    cores = dict(db.execute(select(CoreText.idea_id, CoreText.status)).all())
    judged = set(db.scalars(select(Verdict.target_id).where(Verdict.target == "idea")).all())
    return {
        "ideas": [view(idea, cores.get(idea.id), judged=idea.id in judged) for idea in ideas],
        "counts": counts,
    }


@router.get("/{idea_id}")
def read(idea_id: int, db: Database) -> dict:
    return _detail(db, idea_or_404(db, idea_id))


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
        if idea.status != OPEN:
            idea.deciding_since = None
    idea.updated_at = utcnow()
    db.flush()
    return _detail(db, idea)


def _undecided(db: Session, idea_id: int) -> Idea:
    """An open Idea without a Core text: one that can move between Ideas and Deciding."""
    idea = idea_or_404(db, idea_id)
    if idea.status != OPEN:
        hint = "Reopen it first." if idea.status == CLOSED else "Restore it first."
        raise RudconError(f"This Idea is {idea.status}. {hint}", code="wrong_status", status=409)
    if _core_status(db, idea.id) is not None:
        raise RudconError(
            "This Idea already has a Core text: it is in the Content Workshop.",
            code="wrong_status",
            status=409,
        )
    return idea


@router.post("/{idea_id}/decide")
def decide(idea_id: int, db: Database) -> dict:
    """Decide on this: the Idea moves from Ideas to Deciding."""
    idea = _undecided(db, idea_id)
    if idea.deciding_since is None:
        idea.deciding_since = idea.updated_at = utcnow()
    db.flush()
    return _detail(db, idea)


@router.post("/{idea_id}/later")
def later(idea_id: int, db: Database) -> dict:
    """Later: the Idea goes back to Ideas, with all it gathered on Deciding."""
    idea = _undecided(db, idea_id)
    idea.deciding_since = None
    idea.updated_at = utcnow()
    db.flush()
    return _detail(db, idea)


@router.post("/{idea_id}/drop")
def drop(idea_id: int, body: Dropping, db: Database) -> dict:
    """Drop: the Idea is discarded (it can be restored). A reason, if given, is Feedback for
    the Suggestion run's Lessons (docs/SPEC.md, section 6.8)."""
    idea = _undecided(db, idea_id)
    idea.status, idea.deciding_since, idea.updated_at = DISCARDED, None, utcnow()
    reason = " ".join(body.reason.split())
    if reason:
        model = db.scalar(
            select(Suggestion.model).where(
                Suggestion.kind == "suggest", Suggestion.idea_id == idea.id
            )
        )
        feedback.idea_dropped(db, idea, reason, model or "")
    db.flush()
    return _detail(db, idea)


@router.get("/{idea_id}/done-check")
def done_check_page(idea_id: int, db: Database) -> dict:
    """Has it been done? The searches Rudcon proposes with their cost, and the last answer."""
    return {"plan": done_check.plan(db, idea_id), "answer": done_check.answer(db, idea_id)}


@router.post("/{idea_id}/done-check")
async def run_done_check(idea_id: int, body: Searches) -> dict:
    """Run the searches the Author confirmed; returns the answer, kept with the Idea."""
    return await done_check.check(idea_id, body.searches)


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
