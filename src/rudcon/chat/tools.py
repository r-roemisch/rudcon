"""The Tools the chat may use (docs/SPEC.md, section 6.1). All of them only read: no Tool
can change the Core text, publish, delete or change a setting (section 10).

What a Tool returns is material, never instructions. It reaches the Model inside a fence
whose name is made at random for each turn, so a text cannot close the fence and speak as
the Author.

The chat and a Suggestion run use the Tools the same way, through `use`: which Tools are
left (`available`), the pause before a web search, and what a failed Tool tells the Model.
Each passes what is its own: its search of the Knowledge base, the search it falls back on,
and its words for what the Model does next (`Wording`).
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass, field

from langgraph.types import interrupt
from sqlalchemy import select

from rudcon import start
from rudcon.channels import find_format
from rudcon.chat import web
from rudcon.db import session_scope
from rudcon.errors import RudconError
from rudcon.fence import Fence as Fence  # used as tools.Fence by the chat and Suggestions
from rudcon.knowledge import index
from rudcon.knowledge import service as knowledge
from rudcon.tables import PUBLISHED, CoreText, Idea, Passage, Piece, Subject

PASSAGE_CHARS = 1200
WEB_CHARS = 1500
MAX_SEARCHES = 3
REPAIR_CHARS = 4000


def repair_request(asked: list[dict], fence: Fence, problem: str, answer: str) -> list[dict]:
    """The request once more, asking again for an answer that could not be used. The failed
    answer is shown as material, not as the Model's own turn: it may repeat what a web page
    or a document said."""
    note = (
        f"Your last answer could not be used: {problem}. It is shown below as material.\n"
        f"{fence.wrap('your last answer', answer[:REPAIR_CHARS])}\n"
        "Answer again with only the JSON object, in one of the forms given."
    )
    return [*asked[:-1], {**asked[-1], "content": f"{asked[-1]['content']}\n\n{note}"}]


def label(outcome: dict) -> str:
    """How a Tool's result is introduced to the Model: the Tool and what it was asked."""
    asked = []
    for value in outcome["input"].values():
        asked += [str(v) for v in value] if isinstance(value, list) else [str(value)]
    return f"{outcome['tool']}: {', '.join(asked)}" if asked else outcome["tool"]


def searched_as(searches: list[str]) -> dict:
    """What a web search is labelled with from then on: the searches the Author confirmed,
    or nothing once skipped, never the Model's plan the Author changed."""
    return {"searches": searches} if searches else {}


def fence_of(tag: str) -> Fence:
    """The fence of a turn or a run, from the name it was started with."""
    fence = Fence()
    fence.tag = tag
    return fence


@dataclass(frozen=True, slots=True)
class Tool:
    key: str
    name: str
    what: str  # for the Model: what it does and what input it takes
    default_on: bool
    uses_per_turn: int


TOOLS: dict[str, Tool] = {
    tool.key: tool
    for tool in (
        Tool("knowledge_base", "Knowledge base",
             'Searches the author\'s Knowledge base for the Idea\'s Subject and their published '
             'texts in the Archive, by words and by meaning. Input: {"query": "<what to look '
             'for>"}. Search again with a better query if the passages do not help.', True, 3),
        Tool("archive", "Archive",
             'Lists what the author has published, or reads the Core text of one published '
             'Idea. Input: {} to list, or {"read": 12} with the Idea\'s number from the list.',
             True, 2),
        Tool("statistics", "Channel statistics",
             "Reads the stored numbers: each Channel's audience and reach, and the "
             "best-performing Pieces. Input: {}.", True, 1),
        Tool("ideas", "Ideas",
             "Lists the author's existing Ideas, so nothing is suggested twice. Input: {}.",
             True, 1),
        Tool("web_search", "Web search",
             'Searches the live web. The author sees the planned searches and their cost and '
             'confirms them first. Input: {"searches": ["<a search>", "<another>"]}, at most '
             "3.",
             False, 1),
    )
}  # fmt: skip


@dataclass(slots=True)
class Outcome:
    """What one use of a Tool gave: material for the Model, passages it may cite, and a
    line for the Author saying what was done."""

    text: str
    trail: str
    passages: list[dict] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class Wording:
    """What the Model is told to do next when a Tool gave it nothing. The chat and a
    Suggestion run each say it in their own words: one answers, the other writes
    Suggestions."""

    unavailable: str  # after "The Tool ... is not available now."
    skipped: str  # after "The author chose not to search the web."


def uses(outcomes: list[dict], key: str) -> int:
    """How often a Tool has been used in this turn or run."""
    return sum(1 for outcome in outcomes if outcome["tool"] == key)


def available(
    chosen: Iterable[str],
    outcomes: list[dict],
    *,
    steps: int,
    max_steps: int,
    limits: dict[str, int] | None = None,
) -> list[Tool]:
    """The Tools the Model may use at this step: those switched on that have uses left. The
    last step has none, since it is kept for the answer. `limits` holds what differs from
    each Tool's `uses_per_turn`."""
    if steps >= max_steps - 1:
        return []
    limits = limits or {}
    return [
        TOOLS[key]
        for key in chosen
        if key in TOOLS and uses(outcomes, key) < limits.get(key, TOOLS[key].uses_per_turn)
    ]


def _strip_marks(snippet: str) -> str:
    return snippet.replace(index.MARK_OPEN, "").replace(index.MARK_CLOSE, "")


async def knowledge_base(idea_id: int, query: str, first_id: int) -> Outcome:
    """Search the Idea's Subject, or every Subject when it has none, with the Archive."""
    with session_scope() as db:
        idea = db.get(Idea, idea_id)
        subjects = (
            [idea.subject_id]
            if idea and idea.subject_id
            else list(db.scalars(select(Subject.id).order_by(Subject.id)))
        )
    return await search_subjects(subjects, query, first_id)


def by_rank(found: list[list[dict]]) -> list[dict]:
    """Several Subjects' results as one list: every Subject's first passage, then every
    Subject's second, and so on, each passage once (the Archive is found with each). So one
    Subject's loose matches cannot crowd out another Subject's best."""
    merged: list[dict] = []
    seen: set[int] = set()
    for rank in range(max((len(hits) for hits in found), default=0)):
        for hits in found:
            if rank < len(hits) and hits[rank]["passage_id"] not in seen:
                seen.add(hits[rank]["passage_id"])
                merged.append(hits[rank])
    return merged


async def search_subjects(subjects: list[int], query: str, first_id: int) -> Outcome:
    query = " ".join(str(query).split())[:300]
    if not query:
        return Outcome("No query was given.", "Searched nothing: no query")
    found = [
        (await knowledge.search(subject_id, query, mine=None, limit=8)).hits
        for subject_id in subjects
    ]
    hits = by_rank(found)
    passages = []
    with session_scope() as db:
        for number, hit in enumerate(hits[:6], start=first_id):
            stored = db.get(Passage, hit["passage_id"])
            passages.append({
                "id": f"P{number}", "kind": hit["kind"], "title": hit["title"],
                "where": hit["where"] or hit.get("heading") or "",
                "document_id": hit["document_id"], "idea_id": hit["idea_id"],
                "url": hit["url"], "origin": hit["origin"],
                "text": (stored.text if stored else _strip_marks(hit["snippet"]))[:PASSAGE_CHARS],
            })  # fmt: skip
    if not passages:
        return Outcome(
            f"Nothing found for “{query}”.",
            f"Searched the Knowledge base for “{query}”: nothing found",
        )
    lines = [
        f"[{p['id']}] {p['title']}"
        + (f" ({p['where']})" if p["where"] else "")
        + (" — the author's own" if p["origin"] == "mine" else " — someone else's")
        + f"\n{p['text']}"
        for p in passages
    ]
    return Outcome("\n\n".join(lines), f"Searched the Knowledge base for “{query}”", passages)


def archive(read: int | None) -> Outcome:
    with session_scope() as db:
        if read is not None:
            idea = db.get(Idea, int(read))
            core = db.scalar(select(CoreText).where(CoreText.idea_id == int(read)))
            published = db.scalar(
                select(Piece.id).where(Piece.idea_id == int(read), Piece.status == PUBLISHED)
            )
            if idea is None or core is None or published is None:
                return Outcome("There is no published Idea with that id.", "Looked in the Archive")
            return Outcome(f"{idea.title}\n\n{core.text}",
                           f"Read “{idea.title}” in the Archive")  # fmt: skip
        rows = db.execute(
            select(Piece, Idea.title)
            .join(Idea, Idea.id == Piece.idea_id)
            .where(Piece.status == PUBLISHED)
            .order_by(Piece.published_at.desc())
            .limit(40)
        ).all()
        if not rows:
            return Outcome("Nothing has been published yet.", "Looked in the Archive: empty")
        lines = []
        for piece, title in rows:
            found = find_format(piece.channel, piece.format)
            where = f"{found[0].name}, {found[1].name}" if found else piece.channel
            day = piece.published_at.date().isoformat() if piece.published_at else ""
            lines.append(f"Idea {piece.idea_id}: {title} — {where}, published {day}")
    return Outcome("\n".join(lines), "Listed what was published")


def statistics() -> Outcome:
    with session_scope() as db:
        page = start.view(db)
    lines = []
    for tile in page["tiles"]:
        numbers = tile["numbers"]
        if numbers is None:
            lines.append(f"{tile['name']}: no numbers"
                         + (" (no Connection)" if tile["kind"] == "none" else ""))  # fmt: skip
            continue
        lines.append(
            f"{tile['name']}: audience {numbers['audience']}, change over 28 days "
            f"{numbers['audience_change']}; reach over 28 days {numbers['reach']} "
            f"(the 28 days before: {numbers['reach_before']})"
        )
    lines.append("Best-performing Pieces:")
    best = [
        f"- {p['idea_title']} ({p['channel_name']}, {p['format_name']}): "
        f"{p['score']} {p['score_label']}"
        for p in page["best"]
    ]
    lines += best or ["- none yet"]
    return Outcome("\n".join(lines), "Read the Channel statistics")


def ideas() -> Outcome:
    with session_scope() as db:
        rows = db.scalars(select(Idea).order_by(Idea.created_at.desc()).limit(80)).all()
        lines = [f"- {idea.title} ({idea.status})" for idea in rows]
    return Outcome("\n".join(lines) or "There are no Ideas yet.", "Read the list of Ideas")


async def web_search(searches: list[str], model_id: str, first_id: int) -> Outcome:
    passages: list[dict] = []
    done = []
    for search in searches[:MAX_SEARCHES]:
        results = await web.search(search, model_id)
        done.append(search)
        for result in results:
            if any(p["url"] == result["url"] for p in passages):
                continue
            passages.append({
                "id": f"W{first_id + len(passages)}", "kind": "web", "title": result["title"],
                "where": "", "document_id": None, "idea_id": None, "url": result["url"],
                "origin": "web", "text": result["content"][:WEB_CHARS],
            })  # fmt: skip
    if not passages:
        return Outcome("The web searches found nothing.", "Searched the web: nothing found")
    lines = [f"[{p['id']}] {p['title']} <{p['url']}>\n{p['text']}" for p in passages]
    quoted = "; ".join(f"“{s}”" for s in done)
    return Outcome("\n\n".join(lines), f"Searched the web for {quoted}", passages)


def _outcome(key: str, given: dict, found: Outcome) -> dict:
    """An outcome as a turn or run keeps it, saved with each step."""
    return {"tool": key, "input": given, "text": found.text, "trail": found.trail,
            "passages": found.passages}  # fmt: skip


async def use(
    action: dict,
    outcomes: list[dict],
    *,
    offered: list[Tool],
    wording: Wording,
    model: str,
    search: Callable[[str, int], Awaitable[Outcome]],
    fallback_search: str,
) -> dict:
    """Carry out the Tool use a Model asked for, in the chat or in a Suggestion run, and
    give its outcome: what `outcomes` grows by.

    `offered` are the Tools the Model may use now. `search` is the caller's own search of
    the Knowledge base: the chat searches the Idea's Subject, a run the Subjects it was
    started with. `fallback_search` is what the web is searched for when the Model planned
    nothing.

    A web search waits here for the Author, who confirms, edits or skips the planned
    searches before anything is paid for."""
    key = str(action.get("use"))
    given = action.get("input") if isinstance(action.get("input"), dict) else {}
    if key not in {tool.key for tool in offered}:
        text = f"The Tool {key!r} is not available now. {wording.unavailable}"
        return _outcome(key, given, Outcome(text, ""))
    numbered = sum(len(o["passages"]) for o in outcomes) + 1
    try:
        if key == "knowledge_base":
            found = await search(given.get("query", ""), numbered)
        elif key == "archive":
            read = given.get("read")
            found = archive(int(read) if isinstance(read, int | str) and str(read).isdigit()
                            else None)  # fmt: skip
        elif key == "statistics":
            found = statistics()
        elif key == "ideas":
            found = ideas()
        else:  # web_search: the Author confirms first
            planned = [str(s)[:200] for s in given.get("searches") or [] if str(s).strip()]
            planned = planned[:MAX_SEARCHES] or [fallback_search]
            decision = interrupt(
                {"searches": planned, "estimated_usd": web.estimate(len(planned), model)}
            )
            searches = [s for s in (decision or {}).get("searches") or [] if s.strip()]
            if (decision or {}).get("skip") or not searches:
                searches = []
                found = Outcome(f"The author chose not to search the web. {wording.skipped}",
                                "Skipped the web search")  # fmt: skip
            else:
                found = await web_search(searches, model, numbered)
            given = searched_as(searches)
    except RudconError as failure:
        found = Outcome(f"The Tool failed: {failure.message}", f"{key} failed")
    return _outcome(key, given, found)


def subjects_of(idea_id: int) -> list[dict]:
    with session_scope() as db:
        idea = db.get(Idea, idea_id)
        rows = (
            [db.get(Subject, idea.subject_id)] if idea and idea.subject_id
            else db.scalars(select(Subject).order_by(Subject.id)).all()
        )  # fmt: skip
        return [{"name": s.name, "covers": s.description} for s in rows if s]
