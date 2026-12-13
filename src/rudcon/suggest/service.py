"""Suggestions on Inspiration, and Sharpen on Deciding (docs/SPEC.md, sections 4.2, 6.2).

A Suggestion becomes an Idea only when the Author accepts it; dismissing keeps it, for
Feedback (section 6.8). Setting aside an older run's Suggestions clears them unread and
leaves no Feedback. A run is saved after every step like a chat turn, waits for the Author
before any web search, and can be resumed or discarded after a restart. Suggestion runs do
not judge: an Idea is judged on Deciding.
"""

from __future__ import annotations

import json
import logging
import uuid
from contextlib import asynccontextmanager

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.types import Command
from sqlalchemy import select

from rudcon import feedback, lessons, prompt_versions, runs, settings_store, tracing
from rudcon.chat import tools
from rudcon.chat.service import TOOLS_KEY
from rudcon.db import session_scope
from rudcon.errors import RudconError
from rudcon.knowledge.service import NotFound
from rudcon.llm import language, tasks
from rudcon.llm.catalogue import load
from rudcon.llm.openrouter import ModelError
from rudcon.pieces import json_object
from rudcon.prompt_files import prompt
from rudcon.runs import checkpoints_file
from rudcon.suggest import agent
from rudcon.tables import Idea, IdeaLink, Subject, Suggestion, SuggestionRun, utcnow

log = logging.getLogger("rudcon.suggest")

TOOL_KEYS = list(tools.TOOLS)
INTERRUPTED = "Rudcon stopped during this run. Resume it, or discard it."


def tool_defaults(db) -> dict[str, bool]:
    stored = settings_store.get(db, TOOLS_KEY)
    stored = stored if isinstance(stored, dict) else {}
    return {key: bool(stored.get(key, tool.default_on)) for key, tool in tools.TOOLS.items()}


@asynccontextmanager
async def _graph():
    async with AsyncSqliteSaver.from_conn_string(checkpoints_file()) as saver:
        yield agent.build(saver)


# ── Reading ───────────────────────────────────────────────────────────────────────────


def _suggestion(db, item: Suggestion, run_at: dict | None = None) -> dict:
    return {
        "id": item.id,
        "kind": item.kind,
        "title": item.title,
        "note": item.note,
        "reason": item.reason,
        "rests_on": json.loads(item.rests_on or "[]"),
        "subject_id": item.subject_id,
        "status": item.status,
        "idea_id": item.idea_id,
        "model": item.model,
        "run_id": item.run_id,
        "run_at": (run_at or {}).get(item.run_id),
        "thumb": feedback.thumb(db, "suggestion", item.id),
        "created_at": item.created_at.isoformat(timespec="seconds") + "Z",
    }


def _run_view(run: SuggestionRun | None) -> dict | None:
    if run is None:
        return None
    return {
        "id": run.id,
        "status": run.status,
        "trail": json.loads(run.trail or "[]"),
        "search_plan": json.loads(run.search_plan or "{}"),
        "error": run.error,
        "created_at": run.created_at.isoformat(timespec="seconds") + "Z",
    }


def page(db) -> dict:
    run = db.scalars(select(SuggestionRun).order_by(SuggestionRun.id.desc()).limit(1)).first()
    fresh = db.scalars(
        select(Suggestion)
        .where(Suggestion.kind == "suggest", Suggestion.status == "new")
        .order_by(Suggestion.id.desc())
    ).all()
    names = {key: tool.name for key, tool in tools.TOOLS.items()}
    runs_of = {s.run_id for s in fresh}
    run_at = {
        r.id: r.created_at.isoformat(timespec="seconds") + "Z"
        for r in db.scalars(select(SuggestionRun).where(SuggestionRun.id.in_(runs_of)))
    }
    return {
        "run": _run_view(run),
        "suggestions": [_suggestion(db, s, run_at) for s in fresh],
        "tools": [{"key": k, "name": names[k], "on": on} for k, on in tool_defaults(db).items()],
    }


# ── A run ─────────────────────────────────────────────────────────────────────────────


def _subjects(db, ids: list[int]) -> list[dict]:
    rows = db.scalars(select(Subject).order_by(Subject.id)).all()
    chosen = [s for s in rows if not ids or s.id in ids]
    if not chosen:
        raise RudconError("Choose a Subject, or all of them.", code="invalid_input", status=422)
    return [{"id": s.id, "name": s.name, "covers": s.description} for s in chosen]


async def start(subject_ids: list[int], chosen_tools: list[str]) -> None:
    with session_scope() as db:
        busy = db.scalar(
            select(SuggestionRun.id).where(SuggestionRun.status.in_(("working", "waiting")))
        )
        if busy is not None:
            raise RudconError("A Suggestion run is not finished yet.", code="busy", status=409)
        subjects = _subjects(db, subject_ids)
        model = tasks.setting(db, "suggest").model.id
        active_lessons = lessons.active(db, "suggest")
        picked = [k for k in chosen_tools if k in TOOL_KEYS]
        run = SuggestionRun(
            subjects=json.dumps([s["id"] for s in subjects]),
            tools=json.dumps(picked),
            model=model,
            status="working",
            thread=f"suggest-{uuid.uuid4()}",
        )
        db.add(run)
        db.flush()
        run_id = run.id
    state = {
        "model": model,
        "tools": picked,
        "subjects": subjects,
        "fence": tools.Fence().tag,
        "outcomes": [],
        "steps": 0,
        "lessons": active_lessons,
    }
    await _run(run_id, state)


async def _run(run_id: int, payload) -> None:
    with session_scope() as db:
        run = db.get(SuggestionRun, run_id)
        thread, model = run.thread, run.model
    config = {
        "configurable": {"thread_id": thread},
        **tracing.graph_config("suggestions", f"suggestion-run-{run_id}"),
    }
    try:
        async with _graph() as graph:
            result = await graph.ainvoke(payload, config)
    except RudconError as failure:
        _close(run_id, status="failed", error=failure.message)
        return
    except Exception:
        log.exception("a Suggestion run failed")
        _close(
            run_id,
            status="failed",
            error="The run failed unexpectedly. The details are in Rudcon's log.",
        )
        return
    trail = [o["trail"] for o in result.get("outcomes", []) if o.get("trail")]
    paused = result.get("__interrupt__")
    if paused:
        _close(run_id, status="waiting", trail=trail, search_plan=paused[0].value)
        return
    with session_scope() as db:
        for item in result.get("suggestions", []):
            for ref in item["rests_on"]:
                if ref["kind"] == "idea" and not ref["title"]:
                    idea = db.get(Idea, ref["idea_id"])
                    ref["title"] = idea.title if idea else ""
            suggestion = Suggestion(
                run_id=run_id,
                kind="suggest",
                title=item["title"],
                note=item["note"],
                reason=item["reason"],
                rests_on=json.dumps(item["rests_on"], ensure_ascii=False),
                subject_id=item["subject_id"],
                status="new",
                model=model,
                prompts=prompt_versions.of("suggest"),
            )
            db.add(suggestion)
    _close(run_id, status="done", trail=trail)
    await runs.forget(thread)


def _close(run_id: int, *, status: str, error: str = "", trail=None, search_plan=None) -> None:
    with session_scope() as db:
        run = db.get(SuggestionRun, run_id)
        run.status = status
        run.error = error[:500]
        if trail is not None:
            run.trail = json.dumps(trail, ensure_ascii=False)
        run.search_plan = json.dumps(search_plan or {}, ensure_ascii=False)


def _run_or_404(db, run_id: int) -> SuggestionRun:
    run = db.get(SuggestionRun, run_id)
    if run is None:
        raise NotFound("That Suggestion run does not exist.")
    return run


async def confirm_search(run_id: int, searches: list[str] | None) -> None:
    with session_scope() as db:
        run = _run_or_404(db, run_id)
        if run.status != "waiting":
            raise RudconError(
                "This run is not waiting for a web search.", code="not_waiting", status=409
            )
        run.status = "working"
    decision = (
        {"skip": True}
        if searches is None
        else {"searches": [s.strip()[:200] for s in searches if s.strip()][: tools.MAX_SEARCHES]}
    )
    await _run(run_id, Command(resume=decision))


async def resume(run_id: int) -> None:
    with session_scope() as db:
        run = _run_or_404(db, run_id)
        if run.status not in ("interrupted", "failed"):
            raise RudconError("This run is not interrupted.", code="not_interrupted", status=409)
        run.status, run.error = "working", ""
        thread = run.thread
        subjects = _subjects(db, json.loads(run.subjects))
        state = {
            "model": run.model,
            # A run from before the Judge Tool was removed may still name it.
            "tools": [t for t in json.loads(run.tools) if t in tools.TOOLS],
            "subjects": subjects,
            "fence": tools.Fence().tag,
            "outcomes": [],
            "steps": 0,
            "lessons": lessons.active(db, "suggest"),
        }
    config = {"configurable": {"thread_id": thread}}
    async with _graph() as graph:
        saved = await graph.aget_state(config)
        if saved.next == ("act",) and agent.searches_the_web_next(saved.values):
            # Cut off in a confirmed web search: the confirmation was used up by the searches
            # that ran. Going back to before that step asks the Author again, so nothing is
            # searched, or paid for, a second time unasked.
            await graph.aupdate_state(config, {"action": saved.values["action"]}, as_node="decide")
    await _run(run_id, None if saved.values and saved.next else state)


def discard(db, run_id: int) -> None:
    run = _run_or_404(db, run_id)
    if run.status == "working":
        raise RudconError("This run is still working.", code="busy", status=409)
    ids = db.scalars(select(Suggestion.id).where(Suggestion.run_id == run.id)).all()
    feedback.removed(db, "suggestion", list(ids))
    db.delete(run)


def set_aside(db, run_id: int) -> int:
    """Clear a run's waiting Suggestions unread. They were never decided on, so they leave
    no Feedback. Returns how many were set aside."""
    run = _run_or_404(db, run_id)
    waiting = db.scalars(
        select(Suggestion).where(Suggestion.run_id == run.id, Suggestion.status == "new")
    ).all()
    for item in waiting:
        item.status, item.decided_at = "set_aside", utcnow()
    return len(waiting)


def recover_interrupted() -> int:
    with session_scope() as db:
        stuck = db.scalars(select(SuggestionRun).where(SuggestionRun.status == "working")).all()
        for run in stuck:
            run.status, run.error = "interrupted", INTERRUPTED
        return len(stuck)


# ── Deciding ──────────────────────────────────────────────────────────────────────────


def _suggestion_or_404(db, suggestion_id: int) -> Suggestion:
    item = db.get(Suggestion, suggestion_id)
    if item is None:
        raise NotFound("That Suggestion does not exist.")
    return item


def accept(db, suggestion_id: int) -> int:
    """A Suggestion becomes an Idea; a Sharpen variant rewrites its Idea. Returns the Idea."""
    item = _suggestion_or_404(db, suggestion_id)
    if item.status != "new":
        raise RudconError("This Suggestion was already decided.", code="decided", status=409)
    item.status, item.decided_at = "accepted", utcnow()
    feedback.suggestion_decided(db, item, "accepted")
    if item.kind == "sharpen":
        idea = db.get(Idea, item.idea_id)
        if idea is None:
            raise NotFound("The Idea this variant sharpens is gone.")
        original = f"Originally: {idea.title}" + (f"\n{idea.note}" if idea.note.strip() else "")
        idea.title, idea.note = item.title, f"{item.note}\n\n{original}".strip()
        idea.updated_at = utcnow()
        for other in db.scalars(
            select(Suggestion).where(
                Suggestion.kind == "sharpen",
                Suggestion.idea_id == idea.id,
                Suggestion.status == "new",
                Suggestion.id != item.id,
            )
        ):
            other.status, other.decided_at = "dismissed", utcnow()
        return idea.id
    note = item.note + (f"\n\nWhy now: {item.reason}" if item.reason else "")
    idea = Idea(title=item.title, note=note.strip(), subject_id=item.subject_id, status="open")
    db.add(idea)
    db.flush()
    webs = [r for r in json.loads(item.rests_on or "[]") if r.get("url")]
    for position, ref in enumerate(webs[:10]):
        db.add(
            IdeaLink(
                idea_id=idea.id,
                position=position,
                url=ref["url"][:2000],
                title=(ref.get("title") or "")[:300],
            )
        )
    item.idea_id = idea.id
    return idea.id


def dismiss(db, suggestion_id: int) -> None:
    item = _suggestion_or_404(db, suggestion_id)
    if item.status != "new":
        raise RudconError("This Suggestion was already decided.", code="decided", status=409)
    item.status, item.decided_at = "dismissed", utcnow()
    feedback.suggestion_decided(db, item, "dismissed")


# ── Sharpen ───────────────────────────────────────────────────────────────────────────


def variants(db, idea_id: int) -> list[dict]:
    rows = db.scalars(
        select(Suggestion)
        .where(
            Suggestion.kind == "sharpen",
            Suggestion.idea_id == idea_id,
            Suggestion.status == "new",
        )
        .order_by(Suggestion.id)
    ).all()
    return [_suggestion(db, s) for s in rows]


async def sharpen(idea_id: int) -> None:
    fence = tools.Fence()
    with session_scope() as db:
        idea = db.get(Idea, idea_id)
        if idea is None:
            raise NotFound("That Idea does not exist.")
        subjects = tools.subjects_of(idea_id)
        title, note = idea.title, idea.note
        model = tasks.setting(db, "suggest").model.id
    system = prompt("sharpen").substitute(
        subjects="\n".join(f"- {s['name']}: {s['covers']}" for s in subjects),
        fence_rule=fence.rule,
    )
    asked = [
        {"role": "system", "content": system},
        {"role": "user", "content": fence.wrap("the vague Idea", f"{title}\n\n{note}".strip())},
    ]
    answer = await language.complete("suggest", asked, purpose="sharpen", json_mode=True)
    try:
        parsed = json_object(answer.text)
        found = [
            v
            for v in parsed.get("variants") or []
            if isinstance(v, dict) and str(v.get("title") or "").strip()
        ]
        if not found:
            raise ValueError("no variants")
    except ValueError as problem:
        raise ModelError(
            f"The Model for Suggestions gave no usable variants ({problem}). Try again.",
            code="bad_answer",
            retry=True,
        ) from problem
    with session_scope() as db:
        for old in db.scalars(
            select(Suggestion).where(
                Suggestion.kind == "sharpen",
                Suggestion.idea_id == idea_id,
                Suggestion.status == "new",
            )
        ):
            old.status, old.decided_at = "dismissed", utcnow()
        for variant in found[:3]:
            db.add(
                Suggestion(
                    kind="sharpen",
                    title=str(variant["title"]).strip()[:300],
                    note=str(variant.get("note") or "")[:3000],
                    reason=str(variant.get("reason") or "")[:500],
                    rests_on=json.dumps(
                        [
                            {
                                "kind": "idea",
                                "idea_id": idea_id,
                                "title": title,
                                "url": "",
                                "document_id": None,
                                "where": "the vague Idea it reformulates",
                            }
                        ]
                    ),
                    subject_id=None,
                    status="new",
                    idea_id=idea_id,
                    model=load().models[model].id,
                    prompts=prompt_versions.of("suggest"),
                )
            )
