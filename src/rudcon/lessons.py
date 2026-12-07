"""Lessons (docs/SPEC.md, section 6.8): short rules a Model proposes from Feedback.

"Review feedback" sends the Feedback collected since the last review to a Model, which
proposes Lessons, each resting on at least three Feedback items. A Lesson changes nothing
until the Author switches it on; switched off or deleted, it stops at once. Each belongs to
one place: one Channel's adapting, the Suggestion run, or the chat, and only prompts there
carry it.
"""

from __future__ import annotations

import json
from pathlib import Path
from string import Template

from sqlalchemy import select
from sqlalchemy.orm import Session

from rudcon.channels import BY_KEY
from rudcon.db import session_scope
from rudcon.errors import RudconError
from rudcon.fence import Fence
from rudcon.knowledge.service import NotFound
from rudcon.llm import language
from rudcon.llm.openrouter import ModelError
from rudcon.tables import ChatMessage, Feedback, Lesson, Piece, Suggestion, utcnow

PROMPTS = Path(__file__).parent / "prompts"
MIN_ITEMS = 3
MAX_ITEMS = 120
PLACES = {
    **{f"{key}": f"adapting Pieces for {c.name}" for key, c in BY_KEY.items()},
    "suggest": "the Suggestion run, which proposes new Ideas",
    "chat": "the chat beside the Core text",
}


def view(lesson: Lesson) -> dict:
    return {
        "id": lesson.id,
        "place": lesson.place,
        "place_name": PLACES.get(lesson.place, lesson.place),
        "text": lesson.text,
        "status": lesson.status,
        "rests_on": json.loads(lesson.rests_on or "[]"),
        "created_at": lesson.created_at.isoformat(timespec="seconds") + "Z",
    }


def listed(db: Session) -> list[dict]:
    rows = db.scalars(select(Lesson).where(Lesson.status != "discarded").order_by(Lesson.id))
    return [view(r) for r in rows]


def active(db: Session, place: str) -> list[str]:
    """The Lessons switched on for one place, for its prompts."""
    return list(
        db.scalars(
            select(Lesson.text)
            .where(Lesson.place == place, Lesson.status == "on")
            .order_by(Lesson.id)
        )
    )


def as_rules(texts: list[str], fence: Fence) -> str:
    """The Lessons switched on, as the Author's own guidance. The instructions they join
    must carry `fence.own_rule`."""
    if not texts:
        return ""
    return "Lessons the author switched on:\n" + fence.own(
        "the Lessons", "\n".join(f"- {t}" for t in texts)
    )


def switch(db: Session, lesson_id: int, status: str) -> dict:
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise NotFound("That Lesson does not exist.")
    if status not in ("on", "off", "discarded"):
        raise RudconError(
            "A Lesson is switched on, off, or discarded.", code="invalid_input", status=422
        )
    lesson.status, lesson.decided_at = status, utcnow()
    return view(lesson)


# ── Reviewing Feedback ────────────────────────────────────────────────────────────────


def _what(db: Session, item: Feedback) -> str:
    """One Feedback item in words, with what it is about."""
    value = json.loads(item.value or "{}")
    place = PLACES.get(item.place, item.place)
    if item.kind == "thumb":
        about = ""
        if item.target_gone:
            about = "(something since removed)"
        elif item.target == "piece":
            piece = db.get(Piece, item.target_id)
            about = piece.text[:400] if piece else ""
        elif item.target == "chat_message":
            message = db.get(ChatMessage, item.target_id)
            about = message.text[:400] if message else ""
        elif item.target == "suggestion":
            suggestion = db.get(Suggestion, item.target_id)
            about = suggestion.title if suggestion else ""
        reason = f" because: {value['reason']}" if value.get("reason") else ""
        thumb = "thumbs up" if value.get("up") else "thumbs down"
        return f"{thumb} in {place}{reason}. About: {about}"
    if item.kind == "edit":
        return (
            f"edited a draft in {place} before approving it. The Model wrote: "
            f"{json.dumps(value.get('first'), ensure_ascii=False)[:600]} The author "
            f"approved: {json.dumps(value.get('approved'), ensure_ascii=False)[:600]}"
        )
    if item.kind == "redraft_note":
        return f"asked for a redraft in {place}: {value.get('note', '')}"
    if item.kind == "suggestion":
        return (
            f"{value.get('decision')} the Suggestion “{value.get('title', '')}” "
            f"(reason given: {value.get('reason', '')})"
        )
    if item.kind == "drop":
        came = "a Suggested Idea" if value.get("suggested") else "an Idea"
        return f"dropped {came} as not worth the time, “{value.get('title', '')}”, because: " + (
            value.get("reason", "")
        )
    return ""


async def review() -> list[dict]:
    """Have a Model propose Lessons from the Feedback since the last review."""
    from rudcon.pieces import json_object

    fence = Fence()
    with session_scope() as db:
        items = db.scalars(
            select(Feedback)
            .where(Feedback.reviewed_at.is_(None), Feedback.kind != "correction")
            .order_by(Feedback.id.desc())
            .limit(MAX_ITEMS)
        ).all()
        if len(items) < MIN_ITEMS:
            raise RudconError(
                f"There is too little new Feedback to review: a Lesson needs at least "
                f"{MIN_ITEMS} items behind it.",
                code="too_little",
                status=409,
            )
        lines = [f"[{item.id}] {_what(db, item)}" for item in items]
        ids = [item.id for item in items]
        existing = [
            f"- ({r.place}) {r.text}"
            for r in db.scalars(select(Lesson).where(Lesson.status == "on"))
        ]
    system = Template((PROMPTS / "review_feedback.txt").read_text(encoding="utf-8")).substitute(
        places="\n".join(f"- {key}: {name}" for key, name in PLACES.items()),
        existing="\n".join(existing) or "(none)",
        fence_rule=fence.rule,
    )
    asked = [
        {"role": "system", "content": system},
        {"role": "user", "content": fence.wrap("the feedback", "\n".join(lines))},
    ]
    answer = await language.complete("chat", asked, purpose="review feedback", json_mode=True)
    try:
        proposed = json_object(answer.text).get("lessons") or []
    except ValueError as problem:
        raise ModelError(
            f"The review answered with something unusable ({problem}). Try again.",
            code="bad_answer",
            retry=True,
        ) from problem
    known = set(ids)
    made = []
    with session_scope() as db:
        for item in proposed if isinstance(proposed, list) else []:
            if not isinstance(item, dict):
                continue
            rests = sorted(
                {int(i) for i in item.get("rests_on") or [] if str(i).isdigit() and int(i) in known}
            )
            text = " ".join(str(item.get("text") or "").split())[:500]
            if item.get("place") not in PLACES or not text or len(rests) < MIN_ITEMS:
                continue
            lesson = Lesson(
                place=item["place"],
                text=text,
                status="proposed",
                rests_on=json.dumps(rests),
                model=answer.model,
            )
            db.add(lesson)
            db.flush()
            made.append(view(lesson))
        now = utcnow()
        for item in db.scalars(select(Feedback).where(Feedback.id.in_(ids))):
            item.reviewed_at = now
    return made


def rests_on(db: Session, lesson_id: int) -> list[dict]:
    """The Feedback a Lesson rests on, in words, for the Author to check."""
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise NotFound("That Lesson does not exist.")
    ids = json.loads(lesson.rests_on or "[]")
    rows = db.scalars(select(Feedback).where(Feedback.id.in_(ids)).order_by(Feedback.id)).all()
    return [{"id": r.id, "kind": r.kind, "what": _what(db, r)} for r in rows]
