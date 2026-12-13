"""A round of the Council (docs/SPEC.md, section 6.5), staged so that the Author pays for a
discussion only when the opinions deserve one:

    opinions ──► (the Author: let them discuss?) ──► replies ──► summary

The round is a LangGraph graph saved in SQLite: it pauses after the opinions until the
Author decides, and a round cut off by a restart is resumed or discarded (section 9, rule
10). Each member's answer is written to the round as soon as it arrives, and a member that
fails leaves the others standing, with a retry of its own (rule 4). The calls of a stage
run at the same time.

Members use no Tools. They see the Idea, the Core text, the Voice guide, and what the chat
already holds, including the passages it found.
"""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from collections.abc import Awaitable
from contextlib import asynccontextmanager
from string import Template
from typing import TypedDict

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from sqlalchemy import select

from rudcon import feedback, running, runs, settings_store, tracing
from rudcon.council import seats as seat_config
from rudcon.db import session_scope
from rudcon.errors import RudconError
from rudcon.fence import Fence
from rudcon.knowledge.service import NotFound
from rudcon.knowledge.text import cut
from rudcon.llm import language
from rudcon.llm.catalogue import load
from rudcon.pieces import PROMPTS, VOICE_KEY, json_object
from rudcon.runs import checkpoints_file
from rudcon.tables import ChatMessage, CoreText, CouncilRound, Idea, utcnow

log = logging.getLogger("rudcon.council")

STOPPED = (
    "The Council stopped with an error; the details are in Rudcon's log. Resume the round, "
    "or discard it."
)
CHAT_MESSAGES = 6
# How much of a passage the chat found the members are shown; a longer one is marked as cut.
SOURCE_CHARS = 800


class RoundState(TypedDict, total=False):
    round_id: int
    discuss: bool


def _prompt(file: str, **values) -> str:
    return Template((PROMPTS / f"{file}.txt").read_text(encoding="utf-8")).substitute(**values)


# ── What the members read ─────────────────────────────────────────────────────────────


def _material(db, idea_id: int, round_id: int, fence: Fence) -> str:
    idea = db.get(Idea, idea_id)
    core = db.scalar(select(CoreText).where(CoreText.idea_id == idea_id))
    parts = [
        fence.wrap(
            "the Idea", json.dumps({"title": idea.title, "note": idea.note}, ensure_ascii=False)
        ),
        fence.wrap("the author's Voice guide", settings_store.get(db, VOICE_KEY) or "(none)"),
        fence.wrap("the Core text", core.text if core else "(empty)"),
    ]
    chat = db.scalars(
        select(ChatMessage)
        .where(ChatMessage.idea_id == idea_id, ChatMessage.status == "done")
        .order_by(ChatMessage.id.desc())
        .limit(CHAT_MESSAGES)
    ).all()
    if chat:
        lines = []
        for message in reversed(chat):
            who = "Author" if message.role == "author" else "Chat"
            lines.append(f"{who}: {message.text[:2000]}")
            for source in json.loads(message.sources or "[]"):
                found = cut(source["text"], SOURCE_CHARS)
                lines.append(f"  [{source['id']}] {source['title']}: {found}")
        parts.append(fence.wrap("the chat so far, with the passages it found", "\n".join(lines)))
    earlier = db.scalars(
        select(CouncilRound)
        .where(CouncilRound.idea_id == idea_id, CouncilRound.id < round_id)
        .order_by(CouncilRound.id.desc())
        .limit(2)
    ).all()
    for past in reversed(earlier):
        summary = json.loads(past.summary or "{}")
        gist = summary.get("agreements") or [
            f"{o['name']}: {o['text'][:600]}" for o in json.loads(past.opinions) if o.get("text")
        ]
        parts.append(fence.wrap(f"an earlier round: {past.question[:200]}", "\n".join(gist)))
    return "\n\n".join(parts)


def _round(db, round_id: int) -> CouncilRound:
    found = db.get(CouncilRound, round_id)
    if found is None:
        raise NotFound("That Council round does not exist.")
    return found


def _store(round_id: int, column: str, seat: int, entry: dict) -> None:
    with session_scope() as db:
        found = _round(db, round_id)
        entries = [e for e in json.loads(getattr(found, column)) if e["seat"] != seat]
        entries.append(entry)
        entries.sort(key=lambda e: e["seat"])
        setattr(found, column, json.dumps(entries, ensure_ascii=False))
        found.updated_at = utcnow()


def _gone(model: str) -> str:
    return f"{model} is no longer in the Model catalogue. Choose another on the Models page."


async def _ask(seat: dict, system: str, user: str, purpose: str, max_tokens: int) -> dict:
    spec = load().models.get(seat["model"])
    if spec is None:
        return {"seat": seat["seat"], "name": seat["name"], "model": seat["model"],
                "model_name": seat["model"], "text": "", "status": "failed",
                "error": _gone(seat["model"])}  # fmt: skip
    entry = {"seat": seat["seat"], "name": seat["name"], "model": spec.id, "model_name": spec.name}
    try:
        answer = await language.call(
            spec,
            [{"role": "system", "content": system}, {"role": "user", "content": user}],
            task="council",
            purpose=purpose,
            max_tokens=max_tokens,
        )
    except RudconError as failure:
        return {**entry, "text": "", "status": "failed", "error": failure.message}
    if not answer.text.strip():
        return {**entry, "text": "", "status": "failed", "error": f"{spec.name} gave no answer."}
    return {**entry, "text": answer.text.strip(), "status": "done", "error": ""}


# ── The stages ────────────────────────────────────────────────────────────────────────


async def _opinion(round_id: int, seat: dict) -> None:
    fence = Fence()
    with session_scope() as db:
        found = _round(db, round_id)
        material, question = _material(db, found.idea_id, round_id, fence), found.question
    system = _prompt(
        "council_opinion", name=seat["name"], stance=seat["stance"], fence_rule=fence.rule
    )
    user = f"{material}\n\nThe author's question:\n{question}"
    entry = await _ask(seat, system, user, f"council opinion: {seat['name']}", 900)
    _store(round_id, "opinions", seat["seat"], entry)


async def _reply(round_id: int, seat: dict) -> None:
    fence = Fence()
    with session_scope() as db:
        found = _round(db, round_id)
        material, question = _material(db, found.idea_id, round_id, fence), found.question
        answers = [o for o in json.loads(found.opinions) if o["status"] == "done"]
    heard = "\n\n".join(fence.wrap(f"{o['name']} ({o['model_name']})", o["text"]) for o in answers)
    system = _prompt(
        "council_reply", name=seat["name"], stance=seat["stance"], fence_rule=fence.rule
    )
    user = f"{material}\n\nThe author's question:\n{question}\n\nThe members' answers:\n{heard}"
    entry = await _ask(seat, system, user, f"council reply: {seat['name']}", 700)
    _store(round_id, "replies", seat["seat"], entry)


def _points(value: object) -> list[str]:
    """The points of one of the summary's lists, at most eight. One written as a line of
    text, not as a list of one, is one point: read as a list it would be its letters."""
    if isinstance(value, str):
        value = [value] if value.strip() else []
    return [str(point) for point in value or []][:8] if isinstance(value, list) else []


async def _summary(round_id: int) -> None:
    fence = Fence()
    with session_scope() as db:
        found = _round(db, round_id)
        material, question = _material(db, found.idea_id, round_id, fence), found.question
        seats = json.loads(found.seats)
        said = [*json.loads(found.opinions), *json.loads(found.replies)]
    chair = next((s for s in seats if s["chair"]), seats[0])
    heard = "\n\n".join(
        fence.wrap(f"{e['name']}, {'first answer' if i < len(seats) else 'reply'}", e["text"])
        for i, e in enumerate(said)
        if e["status"] == "done"
    )
    system = _prompt("council_summary", fence_rule=fence.rule)
    user = f"{material}\n\nThe author's question:\n{question}\n\nWhat the members said:\n{heard}"
    spec = load().models.get(chair["model"])
    asked = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    summary: dict = {
        "seat": chair["seat"],
        "name": chair["name"],
        "model": chair["model"],
        "model_name": spec.name if spec else chair["model"],
    }
    try:
        if spec is None:
            raise RudconError(_gone(chair["model"]), code="not_in_catalogue")
        answer = await language.call(
            spec, asked, task="council", purpose="council summary", max_tokens=1500, json_mode=True
        )
        try:
            parsed = json_object(answer.text)
        except ValueError as problem:
            again = asked + [
                {"role": "assistant", "content": answer.text},
                {
                    "role": "user",
                    "content": f"That could not be read: {problem}. "
                    "Answer with only the JSON object.",
                },
            ]
            answer = await language.call(
                spec,
                again,
                task="council",
                purpose="council summary (repair)",
                max_tokens=1500,
                json_mode=True,
            )
            parsed = json_object(answer.text)
        summary.update(
            {
                "agreements": _points(parsed.get("agreements")),
                "disagreements": _points(parsed.get("disagreements")),
                "proposals": [
                    {"label": str(p.get("label") or "A passage")[:120], "text": p["text"].strip()}
                    for p in parsed.get("proposals") or []
                    if isinstance(p, dict) and isinstance(p.get("text"), str) and p["text"].strip()
                ][:5],
                "status": "done",
                "error": "",
            }
        )
    except (RudconError, ValueError) as failure:
        message = failure.message if isinstance(failure, RudconError) else str(failure)
        summary.update(
            {
                "status": "failed",
                "error": message,
                "agreements": [],
                "disagreements": [],
                "proposals": [],
            }
        )
    with session_scope() as db:
        found = _round(db, round_id)
        found.summary = json.dumps(summary, ensure_ascii=False)
        found.updated_at = utcnow()


def _seats_of(round_id: int) -> list[dict]:
    with session_scope() as db:
        return json.loads(_round(db, round_id).seats)


def _missing(round_id: int, column: str) -> list[dict]:
    with session_scope() as db:
        found = _round(db, round_id)
        done = {e["seat"] for e in json.loads(getattr(found, column)) if e["status"] == "done"}
        seats = json.loads(found.seats)
        if column == "replies":
            spoke = {e["seat"] for e in json.loads(found.opinions) if e["status"] == "done"}
            seats = [s for s in seats if s["seat"] in spoke]
    return [s for s in seats if s["seat"] not in done]


async def opinions(state: RoundState) -> dict:
    await asyncio.gather(
        *(_opinion(state["round_id"], s) for s in _missing(state["round_id"], "opinions"))
    )
    _status(state["round_id"], "ready")
    return {}


def pause(state: RoundState) -> dict:
    decision = interrupt({"stage": "opinions"})
    return {"discuss": bool((decision or {}).get("discuss"))}


async def discuss(state: RoundState) -> dict:
    _status(state["round_id"], "discussing")
    await asyncio.gather(
        *(_reply(state["round_id"], s) for s in _missing(state["round_id"], "replies"))
    )
    await _summary(state["round_id"])
    _status(state["round_id"], "done")
    return {}


def _after_pause(state: RoundState) -> str:
    return "discuss" if state.get("discuss") else END


def build(checkpointer):
    graph = StateGraph(RoundState)
    graph.add_node("opinions", opinions)
    graph.add_node("pause", pause)
    graph.add_node("discuss", discuss)
    graph.add_edge(START, "opinions")
    graph.add_edge("opinions", "pause")
    graph.add_conditional_edges("pause", _after_pause, {"discuss": "discuss", END: END})
    graph.add_edge("discuss", END)
    return graph.compile(checkpointer=checkpointer)


def _config(thread: str, idea_id: int) -> dict:
    return {"configurable": {"thread_id": thread},
            **tracing.graph_config("council", f"idea-{idea_id}")}  # fmt: skip


@asynccontextmanager
async def _graph():
    async with AsyncSqliteSaver.from_conn_string(checkpoints_file()) as saver:
        yield build(saver)


def _status(round_id: int, status: str) -> None:
    with session_scope() as db:
        found = _round(db, round_id)
        found.status = status
        found.updated_at = utcnow()


# ── The service ───────────────────────────────────────────────────────────────────────


def view(found: CouncilRound) -> dict:
    return {
        "id": found.id,
        "question": found.question,
        "seats": json.loads(found.seats),
        "strong": found.strong,
        "status": found.status,
        "opinions": json.loads(found.opinions),
        "replies": json.loads(found.replies),
        "summary": json.loads(found.summary or "{}"),
        "created_at": found.created_at.isoformat(timespec="seconds") + "Z",
    }


def rounds(db, idea_id: int) -> list[dict]:
    rows = db.scalars(
        select(CouncilRound).where(CouncilRound.idea_id == idea_id).order_by(CouncilRound.id)
    ).all()
    views = [view(r) for r in rows]
    for found in views:
        for entry in found["opinions"]:
            entry["thumb"] = feedback.thumb(db, "council_round", found["id"], str(entry["seat"]))
        for entry in found["replies"]:
            entry["thumb"] = feedback.thumb(db, "council_round", found["id"], f"{entry['seat']}r")
    return views


def chosen_seats(db, numbers: list[int], strong: bool) -> list[dict]:
    configured = [s for s in seat_config.read(db) if s.model and s.seat in numbers]
    if not configured:
        raise RudconError(
            "Tick at least one seat of the Council.", code="invalid_input", status=422
        )
    if not any(s.chair for s in configured):
        configured[0].chair = True
    return [
        {
            "seat": s.seat,
            "name": s.name,
            "stance": s.stance,
            "chair": s.chair,
            "model": seat_config.model_for(s, strong).id,
        }
        for s in configured
    ]


async def ask(idea_id: int, question: str, numbers: list[int], strong: bool) -> int:
    question = question.strip()[:4000]
    if not question:
        raise RudconError("Ask the Council a question first.", code="invalid_input", status=422)
    with session_scope() as db:
        if db.get(Idea, idea_id) is None:
            raise NotFound("That Idea does not exist.")
        busy = db.scalar(
            select(CouncilRound.id).where(
                CouncilRound.idea_id == idea_id, CouncilRound.status.in_(("opinions", "discussing"))
            )
        )
        if busy is not None:
            raise RudconError("The Council is still answering.", code="busy", status=409)
        found = CouncilRound(
            idea_id=idea_id,
            question=question,
            strong=strong,
            seats=json.dumps(chosen_seats(db, numbers, strong)),
            status="opinions",
            thread=f"council-{uuid.uuid4()}",
        )
        db.add(found)
        db.flush()
        round_id, thread = found.id, found.thread
    await _run(round_id, {"round_id": round_id}, _config(thread, idea_id))
    return round_id


async def _run(round_id: int, given, config: dict) -> None:
    """Run the round's graph from where it stands."""

    async def invoke() -> None:
        async with _graph() as graph:
            await graph.ainvoke(given, config)

    await _guarded(round_id, invoke())
    await _forget_if_done(round_id)


async def _forget_if_done(round_id: int) -> None:
    """A round that is done needs its saved steps no more: a seat or the summary asked
    again works on the round itself."""
    with session_scope() as db:
        found = _round(db, round_id)
        status, thread = found.status, found.thread
    if status == "done":
        await runs.forget(thread)


async def _guarded[T](round_id: int, work: Awaitable[T]) -> T:
    """A failure the members' own retries cannot catch, such as the saved state being
    unreadable, leaves the round interrupted, to resume or discard; never stuck as
    answering, which would refuse every new question about the Idea."""
    try:
        return await work
    except Exception as failure:
        log.exception("Council round %d failed", round_id)
        _status(round_id, "interrupted")
        if isinstance(failure, RudconError):
            raise
        raise RudconError(STOPPED, code="council_failed", status=500, retry=True) from failure


async def let_them_discuss(round_id: int) -> int:
    with session_scope() as db:
        found = _round(db, round_id)
        if found.status != "ready":
            raise RudconError(
                "The Council is not waiting for a discussion.", code="not_ready", status=409
            )
        if not any(o["status"] == "done" for o in json.loads(found.opinions)):
            raise RudconError(
                "No member has answered yet; retry a seat first.", code="no_opinions", status=409
            )
        # At once, so that a second click finds the discussion already started.
        found.status = "discussing"
        thread, idea_id = found.thread, found.idea_id
    await _run(round_id, Command(resume={"discuss": True}), _config(thread, idea_id))
    return idea_id


async def retry_seat(round_id: int, seat: int) -> int:
    """Ask one member again, at the stage the round is at."""
    with session_scope() as db:
        found = _round(db, round_id)
        status, idea_id = found.status, found.idea_id
    member = next((s for s in _seats_of(round_id) if s["seat"] == seat), None)
    if member is None:
        raise NotFound("That seat did not take part in this round.")
    if status not in ("ready", "done"):
        raise RudconError(
            "Wait until the Council has finished this stage.", code="busy", status=409
        )
    with running.job("council seat", (round_id, seat),
                     refuse=f"{member['name']} is being asked again already."):  # fmt: skip
        if status == "ready":
            await _opinion(round_id, member)
        else:
            await _reply(round_id, member)
    return idea_id


async def retry_summary(round_id: int) -> int:
    """Ask the chair again for a summary that failed."""
    with session_scope() as db:
        found = _round(db, round_id)
        summary = json.loads(found.summary or "{}")
        if found.status != "done" or summary.get("status") != "failed":
            raise RudconError("This round has no failed summary to ask for again.",
                              code="not_failed", status=409)  # fmt: skip
        idea_id = found.idea_id
    with running.job("council summary", round_id,
                     refuse="The chair is writing the summary already."):  # fmt: skip
        await _summary(round_id)
    return idea_id


async def resume(round_id: int) -> int:
    with session_scope() as db:
        found = _round(db, round_id)
        if found.status != "interrupted":
            raise RudconError("This round is not interrupted.", code="not_interrupted", status=409)
        found.status = "opinions" if not found.replies or found.replies == "[]" else "discussing"
        thread, idea_id, stage = found.thread, found.idea_id, found.status
    config = _config(thread, idea_id)

    async def read_back():
        async with _graph() as graph:
            return await graph.aget_state(config)

    saved = await _guarded(round_id, read_back())
    if saved.next == ("pause",) and stage == "opinions":
        # The opinions are in: the round waits for the Author's decision again.
        _status(round_id, "ready")
    elif saved.next == ("pause",):
        await _run(round_id, Command(resume={"discuss": True}), config)
    elif stage == "discussing":
        # Cut off inside the discussion: its own steps skip what is already there.
        await _guarded(round_id, discuss({"round_id": round_id}))
        await _forget_if_done(round_id)
    elif saved.values and saved.next:
        await _run(round_id, None, config)
    else:
        await _run(round_id, {"round_id": round_id}, config)
    return idea_id


def discard(db, round_id: int) -> int:
    found = _round(db, round_id)
    if found.status in ("opinions", "discussing"):
        raise RudconError("The Council is still answering.", code="busy", status=409)
    idea_id = found.idea_id
    feedback.removed(db, "council_round", [found.id])
    db.delete(found)
    return idea_id


def recover_interrupted() -> int:
    with session_scope() as db:
        stuck = db.scalars(
            select(CouncilRound).where(CouncilRound.status.in_(("opinions", "discussing")))
        ).all()
        for found in stuck:
            found.status = "interrupted"
        return len(stuck)
