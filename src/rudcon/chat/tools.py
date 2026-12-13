"""The Tools the chat may use (docs/SPEC.md, section 6.1). All of them only read: no Tool
can change the Core text, publish, delete or change a setting (section 10).

What a Tool returns is material, never instructions. It reaches the Model inside a fence
whose name is made at random for each turn, so a text cannot close the fence and speak as
the Author.

The chat and a Suggestion run use the Tools the same way, through `use`: which Tools are
left (`available`), the pause before a web search, and what a failed Tool tells the Model.
Each passes what is its own: its search of the Knowledge base, the search it falls back on,
and its words for what the Model does next (`Wording`).

What a Model gives a Tool is checked before the Tool runs (the input models below). An
input with one plain meaning is put right: one search written as a line of text is one
search, a fourth search is left out, "12" is 12. An input with none, such as a number
where searches belong, is refused, and the Model is told why so it can ask again.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass, field

from langgraph.types import interrupt
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
from sqlalchemy import select

from rudcon import start
from rudcon.answers import ToolUse
from rudcon.channels import find_format
from rudcon.chat import web
from rudcon.db import session_scope
from rudcon.errors import RudconError
from rudcon.fence import Fence as Fence  # used as tools.Fence by the chat and Suggestions
from rudcon.knowledge import index
from rudcon.knowledge import service as knowledge
from rudcon.knowledge.text import LONGEST_PASSAGE, cut
from rudcon.tables import PUBLISHED, CoreText, Idea, Passage, Piece, Subject

log = logging.getLogger("rudcon.chat.tools")

# A passage of the Knowledge base reaches the Model whole: this is the longest one the
# splitter makes. Before, it was cut at 1,200 and still cited as the passage.
PASSAGE_CHARS = LONGEST_PASSAGE
# A web page is longer than a Model needs: its text is cut here, and marked as cut.
WEB_CHARS = 1500
# A search of the Knowledge base looks at this many results of each Subject and gives the
# Model this many passages in all.
FOUND_PER_SUBJECT = 8
PASSAGES_GIVEN = 6
MAX_SEARCHES = 3
SEARCH_CHARS = 200
QUERY_CHARS = 300
REPAIR_CHARS = 4000
# The largest number an Idea can have: what SQLite keeps in a whole-number column of
# four bytes, far above any real one.
MAX_NUMBER = 2**31 - 1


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


class ToolInput(BaseModel):
    """What a Tool takes, as a Model gave it. Keys the Tool does not take are left out."""

    model_config = ConfigDict(extra="ignore")


class NoInput(ToolInput):
    """Channel statistics and the Ideas take nothing."""


class QueryInput(ToolInput):
    query: str = Field(default="", validate_default=True)

    @field_validator("query", mode="before")
    @classmethod
    def words_to_look_for(cls, value: object) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError('"query" must be the words to look for, as text')
        return " ".join(value.split())[:QUERY_CHARS]


class ArchiveInput(ToolInput):
    read: int | None = None

    @field_validator("read", mode="before")
    @classmethod
    def an_ideas_number(cls, value: object) -> int | None:
        if value is None:
            return None
        if isinstance(value, str):
            digits = value.strip()
            if digits.isascii() and digits.isdigit() and len(digits) <= 10:
                value = int(digits)
        elif isinstance(value, float) and value.is_integer():
            value = int(value)
        if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= MAX_NUMBER:
            raise ValueError('"read" must be the number of an Idea from the list, like 12')
        return value


class WebSearchInput(ToolInput):
    searches: list[str] = Field(default_factory=list)

    @field_validator("searches", mode="before")
    @classmethod
    def up_to_three_lines(cls, value: object) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            value = [value]  # one search, written as a line of text instead of a list of one
        if not isinstance(value, list) or not all(isinstance(s, str) for s in value):
            raise ValueError('"searches" must be a list of searches, each a line of text')
        lines = (" ".join(s.split())[:SEARCH_CHARS] for s in value)
        return [line for line in lines if line][:MAX_SEARCHES]


def why_refused(problem: ValidationError) -> str:
    """What was wrong with a Tool's input, in the input model's own words."""
    reasons = [str(error["msg"]).removeprefix("Value error, ") for error in problem.errors()]
    return "; ".join(dict.fromkeys(reasons))


@dataclass(frozen=True, slots=True)
class Tool:
    key: str
    name: str
    what: str  # for the Model: what it does and what input it takes
    default_on: bool
    uses_per_turn: int
    takes: type[ToolInput]  # what its input is checked against


TOOLS: dict[str, Tool] = {
    tool.key: tool
    for tool in (
        Tool("knowledge_base", "Knowledge base",
             'Searches the author\'s Knowledge base for the Idea\'s Subject and their published '
             'texts in the Archive, by words and by meaning. Input: {"query": "<what to look '
             'for>"}. Search again with a better query if the passages do not help.', True, 3,
             QueryInput),
        Tool("archive", "Archive",
             'Lists what the author has published, or reads the Core text of one published '
             'Idea. Input: {} to list, or {"read": 12} with the Idea\'s number from the list.',
             True, 2, ArchiveInput),
        Tool("statistics", "Channel statistics",
             "Reads the stored numbers: each Channel's audience and reach, and the "
             "best-performing Pieces. Input: {}.", True, 1, NoInput),
        Tool("ideas", "Ideas",
             "Lists the author's existing Ideas, so nothing is suggested twice. Input: {}.",
             True, 1, NoInput),
        Tool("web_search", "Web search",
             'Searches the live web. The author sees the planned searches and their cost and '
             'confirms them first. Input: {"searches": ["<a search>", "<another>"]}, at most '
             "3.",
             False, 1, WebSearchInput),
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
    refused: str  # after "The input for ... could not be used: ..."
    skipped: str  # after "The author chose not to search the web."
    failed: str  # after "The Tool failed unexpectedly."


def uses(outcomes: list[dict], key: str) -> int:
    """How often a Tool has been used in this turn or run. An input the Tool refused is a
    step, not a use: the Model may ask again, and a web search still has its one use."""
    return sum(1 for o in outcomes if o["tool"] == key and not o.get("refused"))


def used(outcomes: list[dict]) -> set[str]:
    """The Tools used so far in this turn or run."""
    return {o["tool"] for o in outcomes if not o.get("refused")}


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
        (await knowledge.search(subject_id, query, mine=None, limit=FOUND_PER_SUBJECT)).hits
        for subject_id in subjects
    ]
    hits = by_rank(found)
    passages = []
    with session_scope() as db:
        for number, hit in enumerate(hits[:PASSAGES_GIVEN], start=first_id):
            stored = db.get(Passage, hit["passage_id"])
            passages.append({
                "id": f"P{number}", "kind": hit["kind"], "title": hit["title"],
                "where": hit["where"] or hit.get("heading") or "",
                "document_id": hit["document_id"], "idea_id": hit["idea_id"],
                "url": hit["url"], "origin": hit["origin"],
                "text": cut(stored.text if stored else _strip_marks(hit["snippet"]),
                            PASSAGE_CHARS),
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
                "origin": "web", "text": cut(result["content"], WEB_CHARS),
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

    The input is checked first. One the Tool cannot take is refused: the outcome says
    why, nothing runs, and it does not count as a use of the Tool.

    A web search waits here for the Author, who confirms, edits or skips the planned
    searches before anything is paid for.

    A Tool that fails, in a way Rudcon foresaw or not, does not end the turn or the run:
    the Model is told, and the Author sees it among the steps."""
    asked_for = ToolUse.of(action)
    key, given = asked_for.use, asked_for.input
    if key not in {tool.key for tool in offered}:
        text = f"The Tool {key!r} is not available now. {wording.unavailable}"
        return _outcome(key, given, Outcome(text, ""))
    try:
        asked = TOOLS[key].takes.model_validate(given)
    except ValidationError as problem:
        text = f"The input for {key} could not be used: {why_refused(problem)}. {wording.refused}"
        return {**_outcome(key, given, Outcome(text, "")), "refused": True}
    numbered = sum(len(o["passages"]) for o in outcomes) + 1
    searches: list[str] = []
    if key == "web_search":
        # The Author confirms first. This pause stands outside the handlers below, which
        # would otherwise take it for a failure: LangGraph pauses by raising.
        planned = asked.searches or [fallback_search]
        decision = interrupt(
            {"searches": planned, "estimated_usd": web.estimate(len(planned), model)}
        )
        searches = [s for s in (decision or {}).get("searches") or [] if s.strip()]
        if (decision or {}).get("skip") or not searches:
            skipped = Outcome(f"The author chose not to search the web. {wording.skipped}",
                              "Skipped the web search")  # fmt: skip
            return _outcome(key, searched_as([]), skipped)
    try:
        if key == "knowledge_base":
            found = await search(asked.query, numbered)
        elif key == "archive":
            found = archive(asked.read)
        elif key == "statistics":
            found = statistics()
        elif key == "ideas":
            found = ideas()
        else:
            found = await web_search(searches, model, numbered)
            given = searched_as(searches)
    except RudconError as failure:
        found = Outcome(f"The Tool failed: {failure.message}", f"{key} failed")
    except Exception:
        # Anything nobody foresaw, such as a database error: the details go to the log.
        log.exception("the Tool %s failed unexpectedly", key)
        found = Outcome(f"The Tool failed unexpectedly. {wording.failed}", f"{key} failed")
    return _outcome(key, given, found)


def subjects_of(idea_id: int) -> list[dict]:
    with session_scope() as db:
        idea = db.get(Idea, idea_id)
        rows = (
            [db.get(Subject, idea.subject_id)] if idea and idea.subject_id
            else db.scalars(select(Subject).order_by(Subject.id)).all()
        )  # fmt: skip
        return [{"name": s.name, "covers": s.description} for s in rows if s]
