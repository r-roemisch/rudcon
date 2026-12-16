"""The chat beside the Core text: one conversation per Idea, kept between sessions
(docs/SPEC.md, section 6.4).

A turn runs as a LangGraph graph (rudcon.chat.agent) saved in SQLite after every step,
under a thread of its own. If Rudcon stops in the middle of a turn, the answer is marked
interrupted at the next start, and the Author resumes it from the last saved step or
discards it (section 9, rule 10). A turn that wants to search the web waits for the
Author's confirmation the same way.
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
from rudcon.chat import agent, live, tools
from rudcon.council import seats as seat_config
from rudcon.db import session_scope
from rudcon.errors import RudconError
from rudcon.knowledge.service import NotFound
from rudcon.llm import tasks
from rudcon.llm.catalogue import load
from rudcon.pieces import VOICE_KEY
from rudcon.runs import checkpoints_file
from rudcon.tables import ChatMessage, CoreText, Idea, utcnow

log = logging.getLogger("rudcon.chat")

TOOLS_KEY = "tools:defaults"
MESSAGE_CHARS = 8000
INTERRUPTED = "Rudcon stopped while answering. Resume it from where it stopped, or discard it."


@asynccontextmanager
async def _graph():
    async with AsyncSqliteSaver.from_conn_string(checkpoints_file()) as saver:
        yield agent.build(saver)


# ── Tools switched on by default ──────────────────────────────────────────────────────


def tool_defaults(db) -> dict[str, bool]:
    stored = settings_store.get(db, TOOLS_KEY)
    stored = stored if isinstance(stored, dict) else {}
    return {key: bool(stored.get(key, tool.default_on)) for key, tool in tools.TOOLS.items()}


def set_tool_defaults(db, chosen: dict[str, bool]) -> dict[str, bool]:
    stored = settings_store.get(db, TOOLS_KEY)
    current = {**(stored if isinstance(stored, dict) else {}), **tool_defaults(db)}
    current.update({k: bool(v) for k, v in chosen.items() if k in tools.TOOLS})
    current.pop("judge", None)  # the Judge Tool of Suggestion runs, removed with Deciding
    settings_store.put(db, TOOLS_KEY, current)
    return current


# ── Reading ───────────────────────────────────────────────────────────────────────────


def _view(message: ChatMessage, db=None) -> dict:
    spec = load().models.get(message.model) if message.model else None
    name = spec.name if spec else message.model
    speaker = (
        json.loads(message.request or "{}").get("speaker") if message.role == "model" else None
    )
    now = live.of(message.id) if message.status == "working" else None
    return {
        "id": message.id,
        "role": message.role,
        "text": message.text,
        "model": message.model,
        "model_name": f"{speaker['name']} ({name})" if speaker else name,
        "status": message.status,
        # While the answer is still being written: the Tools used so far, the Tool in use
        # now, and the answer as far as it has come.
        "trail": json.loads(message.trail or "[]") + (list(now.steps) if now else []),
        "doing": _doing(now.tool) if now else "",
        "partial": now.text if now else "",
        "sources": json.loads(message.sources or "[]"),
        "inserts": json.loads(message.inserts or "[]"),
        "search_plan": json.loads(message.search_plan or "{}"),
        "error": message.error,
        "thumb": feedback.thumb(db, "chat_message", message.id) if db is not None else None,
        "created_at": message.created_at.isoformat(timespec="seconds") + "Z",
    }


def _doing(tool: str) -> str:
    """The Tool in use right now, by its name; empty between Tools."""
    found = tools.TOOLS.get(tool)
    return found.name if found else ""


def conversation(db, idea_id: int) -> dict:
    if db.get(Idea, idea_id) is None:
        raise NotFound("That Idea does not exist.")
    rows = db.scalars(
        select(ChatMessage).where(ChatMessage.idea_id == idea_id).order_by(ChatMessage.id)
    ).all()
    chat_default = tasks.setting(db, "chat").model.id
    return {
        "messages": [_view(row, db) for row in rows],
        "tools": [
            {"key": tool.key, "name": tool.name, "on": on}
            for (key, on), tool in zip(
                tool_defaults(db).items(), tools.TOOLS.values(), strict=True
            )  # fmt: skip
        ],
        "models": [
            {"id": spec.id, "name": spec.name, "maker": spec.maker}
            for spec in load().of_kind("language")
        ],
        "seats": [
            {"id": f"seat:{s.seat}", "name": f"{s.name} ({load().models[s.model].name})"}
            for s in seat_config.read(db)
            if s.model
        ],
        "default_model": chat_default,
    }


# ── A turn ────────────────────────────────────────────────────────────────────────────


def _context(db, idea: Idea) -> dict:
    core = db.scalar(select(CoreText).where(CoreText.idea_id == idea.id))
    return {
        "idea": {"title": idea.title, "note": idea.note,
                 "links": [{"title": link.title, "url": link.url} for link in idea.links]},
        "subjects": tools.subjects_of(idea.id),
        "voice": settings_store.get(db, VOICE_KEY) or "",
        "core_text": core.text if core else "",
    }  # fmt: skip


def _history(db, idea_id: int, before_id: int) -> list[dict]:
    rows = db.scalars(
        select(ChatMessage)
        .where(
            ChatMessage.idea_id == idea_id, ChatMessage.id < before_id, ChatMessage.status == "done"
        )  # fmt: skip
        .order_by(ChatMessage.id)
    ).all()
    return [{"role": row.role, "text": row.text} for row in rows]


def _initial(db, answer: ChatMessage) -> dict:
    """The state a turn starts from, read from the Author's message before the answer."""
    asked = db.scalars(
        select(ChatMessage)
        .where(
            ChatMessage.idea_id == answer.idea_id,
            ChatMessage.id < answer.id,
            ChatMessage.role == "author",
        )  # fmt: skip
        .order_by(ChatMessage.id.desc())
        .limit(1)
    ).first()
    request = json.loads(asked.request or "{}") if asked else {}
    idea = db.get(Idea, answer.idea_id)
    speaker = json.loads(answer.request or "{}").get("speaker")
    return {
        "speaker": speaker,
        "lessons": lessons.active(db, "chat"),
        "idea_id": answer.idea_id,
        "model": answer.model,
        "tools": request.get("tools", []),
        "request": asked.text if asked else "",
        "selection": request.get("selection", ""),
        "history": _history(db, answer.idea_id, asked.id if asked else answer.id),
        "context": _context(db, idea),
        "fence": tools.Fence().tag,
        "outcomes": [],
        "steps": 0,
    }


async def send(idea_id: int, text: str, model: str, chosen: list[str], selection: str) -> None:
    """The Author's message, and the Model's answer to it."""
    text = text.strip()[:MESSAGE_CHARS]
    if not text:
        raise RudconError("Write a message first.", code="invalid_input", status=422)
    with session_scope() as db:
        idea = db.get(Idea, idea_id)
        if idea is None:
            raise NotFound("That Idea does not exist.")
        busy = db.scalar(
            select(ChatMessage.id).where(
                ChatMessage.idea_id == idea_id, ChatMessage.status.in_(("working", "waiting"))
            )
        )
        if busy is not None:
            raise RudconError("The last answer is not finished yet. Wait for it, or discard "
                              "it first.", code="busy", status=409)  # fmt: skip
        speaker = None
        if model.startswith("seat:"):
            # One Council seat, addressed in the chat: its Model, speaking from its stance.
            seat = next((s for s in seat_config.read(db) if f"seat:{s.seat}" == model), None)
            if seat is not None and seat.gone:
                raise RudconError(f"That Council seat's Model, {seat.gone}, is no longer in the "
                                  "Model catalogue. Choose another on the Models page.",
                                  code="invalid_input", status=422)  # fmt: skip
            if seat is None or not seat.model:
                raise RudconError("That Council seat is empty.", code="invalid_input", status=422)
            speaker, model = {"name": seat.name, "stance": seat.stance}, seat.model
        spec = load().models.get(model)
        if spec is None or spec.kind != "language":
            model = tasks.setting(db, "chat").model.id
        request = {"tools": [k for k in chosen if k in tools.TOOLS],
                   "selection": selection.strip()[:MESSAGE_CHARS]}  # fmt: skip
        db.add(ChatMessage(idea_id=idea_id, role="author", text=text, model="", status="done",
                           request=json.dumps(request, ensure_ascii=False)))  # fmt: skip
        answer = ChatMessage(
            idea_id=idea_id,
            role="model",
            text="",
            model=model,
            status="working",
            thread=f"chat-{uuid.uuid4()}",
            request=json.dumps({"speaker": speaker} if speaker else {}, ensure_ascii=False),
        )
        # fmt: skip
        db.add(answer)
        db.flush()
        answer_id, state = answer.id, _initial(db, answer)
    await _run(answer_id, state)


async def _run(answer_id: int, payload) -> None:
    with session_scope() as db:
        answer = db.get(ChatMessage, answer_id)
        thread, idea_id = answer.thread, answer.idea_id
    config = {
        "configurable": {"thread_id": thread},
        **tracing.graph_config("chat", f"idea-{idea_id}"),
    }
    try:
        async with _graph() as graph:
            with live.following(answer_id):
                result = await graph.ainvoke(payload, config)
    except RudconError as failure:
        _close(answer_id, status="failed", error=failure.message)
        return
    except Exception:
        log.exception("a chat turn failed")
        _close(answer_id, status="failed", error="The answer failed unexpectedly. The details "
                                                 "are in Rudcon's log.")  # fmt: skip
        return
    trail = [o["trail"] for o in result.get("outcomes", []) if o.get("trail")]
    paused = result.get("__interrupt__")
    if paused:
        _close(answer_id, status="waiting", trail=trail, search_plan=paused[0].value)
        return
    _close(answer_id, status="done", text=result.get("reply", ""), trail=trail,
           sources=result.get("sources", []), inserts=result.get("inserts", []))  # fmt: skip
    await runs.forget(thread)


def _close(answer_id: int, *, status: str, text: str = "", error: str = "",
           trail=None, sources=None, inserts=None, search_plan=None) -> None:  # fmt: skip
    with session_scope() as db:
        answer = db.get(ChatMessage, answer_id)
        if answer is None:
            return
        answer.status = status
        answer.text = text or answer.text
        answer.error = error[:500]
        if status == "done":
            # The instructions the answer was written with, beside its Model.
            answer.prompts = prompt_versions.of("chat")
        if trail is not None:
            answer.trail = json.dumps(trail, ensure_ascii=False)
        if sources is not None:
            answer.sources = json.dumps(sources, ensure_ascii=False)
        if inserts is not None:
            answer.inserts = json.dumps(inserts, ensure_ascii=False)
        answer.search_plan = json.dumps(search_plan or {}, ensure_ascii=False)
        answer.updated_at = utcnow()


def _answer_or_404(db, message_id: int) -> ChatMessage:
    answer = db.get(ChatMessage, message_id)
    if answer is None or answer.role != "model":
        raise NotFound("That answer does not exist.")
    return answer


async def confirm_search(message_id: int, searches: list[str] | None) -> int:
    """The Author confirms (perhaps edited) web searches, or skips them with None."""
    with session_scope() as db:
        answer = _answer_or_404(db, message_id)
        if answer.status != "waiting":
            raise RudconError("This answer is not waiting for a web search.", code="not_waiting",
                              status=409)  # fmt: skip
        answer.status = "working"
        idea_id = answer.idea_id
    decision = {"skip": True} if searches is None else {
        "searches": [s.strip()[:200] for s in searches if s.strip()][: tools.MAX_SEARCHES]
    }  # fmt: skip
    await _run(message_id, Command(resume=decision))
    return idea_id


async def resume(message_id: int) -> int:
    """Carry on with an answer that Rudcon stopped in the middle of."""
    with session_scope() as db:
        answer = _answer_or_404(db, message_id)
        if answer.status not in ("interrupted", "failed"):
            raise RudconError("This answer is not interrupted.", code="not_interrupted",
                              status=409)  # fmt: skip
        answer.status = "working"
        answer.error = ""
        idea_id, thread, state = answer.idea_id, answer.thread, _initial(db, answer)
    config = {"configurable": {"thread_id": thread}}
    async with _graph() as graph:
        saved = await graph.aget_state(config)
        if saved.next == ("act",) and agent.searches_the_web_next(saved.values):
            # Cut off in a confirmed web search: the confirmation was used up by the searches
            # that ran. Going back to before that step asks the Author again, so nothing is
            # searched, or paid for, a second time unasked.
            await graph.aupdate_state(config, {"action": saved.values["action"]}, as_node="decide")
    # From the last saved step when there is one; otherwise from the start.
    await _run(message_id, None if saved.values and saved.next else state)
    return idea_id


def discard(db, message_id: int) -> int:
    answer = _answer_or_404(db, message_id)
    if answer.status in ("working",):
        raise RudconError("This answer is still being written.", code="busy", status=409)
    idea_id = answer.idea_id
    feedback.removed(db, "chat_message", [answer.id])
    db.delete(answer)
    return idea_id


def recover_interrupted() -> int:
    """At start: answers that were being written when Rudcon stopped."""
    with session_scope() as db:
        stuck = db.scalars(select(ChatMessage).where(ChatMessage.status == "working")).all()
        for answer in stuck:
            answer.status = "interrupted"
            answer.error = INTERRUPTED
        return len(stuck)
