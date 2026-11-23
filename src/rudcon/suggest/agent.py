"""A Suggestion run (docs/SPEC.md, section 6.2), as a LangGraph loop like the chat's:

    decide ──► act ──► decide ──► … ──► finish

The Model plans and uses the Tools the Author ticked: the Knowledge base of the chosen
Subjects, the Archive, Channel statistics, the Ideas, and the web, which waits for the
Author to confirm the planned searches. Then it writes up to five Suggestions, each with a
one-line reason of at most 15 words, short enough for one row on Inspiration, and what it
rests on. Trends and new topics are not lists of their own:
they are the reasons behind Suggestions.
"""

from __future__ import annotations

import json
import re
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from rudcon import lessons as lesson_rules
from rudcon.chat import tools, web
from rudcon.errors import RudconError
from rudcon.llm import language
from rudcon.llm.catalogue import load
from rudcon.llm.openrouter import ModelError
from rudcon.pieces import json_object

MAX_STEPS = 8
MAX_SUGGESTIONS = 5
USE_FORM = '{"use": "<tool>", "input": {}}, where "input" holds what the Tool takes, as said above'
USES = {"knowledge_base": 3, "archive": 1, "statistics": 1, "ideas": 1, "web_search": 1}


class RunState(TypedDict, total=False):
    model: str
    tools: list[str]
    subjects: list[dict]  # {"id", "name", "covers"}
    lessons: list[str]
    fence: str
    outcomes: list[dict]
    action: dict
    steps: int
    suggestions: list[dict]


def _fence(state: RunState) -> tools.Fence:
    fence = tools.Fence()
    fence.tag = state["fence"]
    return fence


def _available(state: RunState) -> list[tools.Tool]:
    if state.get("steps", 0) >= MAX_STEPS - 1:
        return []
    used = [o["tool"] for o in state.get("outcomes", [])]
    return [
        tools.TOOLS[key]
        for key in state.get("tools", [])
        if key in tools.TOOLS and used.count(key) < USES.get(key, 1)
    ]


def messages(state: RunState) -> list[dict]:
    fence = _fence(state)
    available = _available(state)
    rules = [
        "You find new Ideas for an author's content. The author publishes on their website "
        "(a blog), on X, on YouTube (Shorts and Livestreams) and on LinkedIn.",
        "",
        "How you work:",
        "- First look, one Tool per step: what the author's Knowledge base holds on the "
        "Subject, which Ideas they already have (read them before you write Suggestions "
        "whenever you may), and what they have published and how it did.",
        *(
            [
                "- Web search is ticked: plan up to three searches and use web_search before you "
                "write the Suggestions. The author sees them first."
            ]
            if _web_owed(state)
            else []
        ),
        f"- Then propose up to {MAX_SUGGESTIONS} Suggestions: Ideas that are new to this "
        "author, useful to their readers, and specific enough to start writing tomorrow.",
        "- Never repeat an Idea the author already has, in other words or from a slightly "
        "different side of the same angle. If a Suggestion is close to an existing Idea, "
        "replace it.",
        "- Trends and new topics are not lists of their own: they are the reasons behind "
        "Suggestions.",
        "- Each Suggestion has:",
        '  - "title": one clear Idea for a piece of content;',
        '  - "note": the angle, in two or three sentences;',
        '  - "reason": why this, why now, why this author, in at most 15 words. Count them: '
        "a reason of 16 words is wrong;",
        '  - "rests_on": only ids that appear in the material you were given, like P2 or W1, '
        'or an Archive Idea as "Idea 12" with its number from the Archive list. Never make up '
        "an id or a web address; leave the list empty rather than guess;",
        '  - "subject": its Subject by name.',
        "- Do not invent facts, numbers or sources.",
        f"- {fence.rule}",
        "",
    ]
    if state.get("lessons"):
        rules += [fence.own_rule, lesson_rules.as_rules(state["lessons"], fence), ""]
    if available:
        rules.append("Tools you may use now:")
        rules += [f"- {tool.key}: {tool.what}" for tool in available]
    else:
        rules.append("No Tools are available now: write the Suggestions.")
    rules += [
        "",
        "Answer with one JSON object and nothing else, in one of these forms:",
        *([USE_FORM] if available else []),
        '{"suggestions": [{"title": "...", "note": "...", "reason": "...", '
        '"rests_on": ["W1", "Idea 12"], "subject": "<Subject name>"}]}',
    ]
    parts = [
        fence.wrap(
            "the author's Subjects",
            json.dumps(
                [{"name": s["name"], "covers": s["covers"]} for s in state["subjects"]],
                ensure_ascii=False,
            ),
        )
    ]
    for outcome in state.get("outcomes", []):
        parts.append(fence.wrap(tools.label(outcome), outcome["text"]))
    parts.append(
        "Find Suggestions for the author."
        if not available or not state.get("outcomes")
        else "Use another Tool, or write the Suggestions."
    )
    return [
        {"role": "system", "content": "\n".join(rules)},
        {"role": "user", "content": "\n\n".join(parts)},
    ]


async def _call(state: RunState, asked: list[dict]) -> str:
    spec = load().models.get(state["model"])
    if spec is None or spec.kind != "language":
        raise ModelError("Suggestions need a language Model.", code="wrong_kind")
    answer = await language.call_as("suggest", spec, asked, purpose="suggestion run",
                                    json_mode=True)  # fmt: skip
    return answer.text


async def decide(state: RunState) -> dict:
    asked = messages(state)
    text = await _call(state, asked)
    try:
        action = json_object(text)
    except ValueError as problem:
        again = tools.repair_request(asked, _fence(state), str(problem), text)
        action = json_object(await _call(state, again))  # a second failure fails the run
    return {"action": action, "steps": state.get("steps", 0) + 1}


def _web_owed(state: RunState) -> bool:
    """Web search is ticked and not used yet: the run plans its searches before it writes
    Suggestions, so the Author sees them (docs/SPEC.md, section 6.2)."""
    used = {o["tool"] for o in state.get("outcomes", [])}
    return "web_search" in state.get("tools", []) and "web_search" not in used


def route(state: RunState) -> str:
    action = state.get("action") or {}
    if state.get("steps", 0) >= MAX_STEPS:
        return "finish"
    if "use" in action or _web_owed(state):
        return "act"
    return "finish"


def _next_use(state: RunState) -> dict:
    """The Tool use `act` carries out: the Model's, or the ticked web search still owed."""
    action = state["action"]
    if "use" not in action and _web_owed(state):
        # Suggestions written before the ticked web search: plan the searches first.
        action = {"use": "web_search", "input": {"searches": action.get("searches") or []}}
    return action


def searches_the_web_next(state: RunState) -> bool:
    """Whether `act`, run from this state, is the web search: the step that waits for the
    Author's confirmation before anything is paid for."""
    return str(_next_use(state).get("use")) == "web_search"


async def act(state: RunState) -> dict:
    action = _next_use(state)
    key = str(action.get("use"))
    given = action.get("input") if isinstance(action.get("input"), dict) else {}
    outcomes = list(state.get("outcomes", []))
    if key not in {tool.key for tool in _available(state)}:
        text = f"The Tool {key!r} is not available now. Use another, or write the Suggestions."
        outcomes.append({"tool": key, "input": given, "text": text, "trail": "", "passages": []})
        return {"outcomes": outcomes}
    numbered = sum(len(o["passages"]) for o in outcomes) + 1
    try:
        if key == "knowledge_base":
            found = await tools.search_subjects(
                [s["id"] for s in state["subjects"]], given.get("query", ""), numbered
            )
        elif key == "archive":
            read = given.get("read")
            found = tools.archive(int(read) if str(read or "").isdigit() else None)
        elif key == "statistics":
            found = tools.statistics()
        elif key == "ideas":
            found = tools.ideas()
        else:
            planned = [str(s)[:200] for s in given.get("searches") or [] if str(s).strip()]
            planned = planned[: tools.MAX_SEARCHES] or [
                "new developments in " + ", ".join(s["name"] for s in state["subjects"])
            ]
            decision = interrupt(
                {
                    "searches": planned,
                    "estimated_usd": web.estimate(len(planned), state["model"]),
                }
            )
            searches = [s for s in (decision or {}).get("searches") or [] if s.strip()]
            if (decision or {}).get("skip") or not searches:
                searches = []
                found = tools.Outcome(
                    "The author chose not to search the web. Write the "
                    "Suggestions with what you have.",
                    "Skipped the web search",
                )
            else:
                found = await tools.web_search(searches, state["model"], numbered)
            given = tools.searched_as(searches)
    except RudconError as failure:
        found = tools.Outcome(f"The Tool failed: {failure.message}", f"{key} failed")
    outcomes.append(
        {
            "tool": key,
            "input": given,
            "text": found.text,
            "trail": found.trail,
            "passages": found.passages,
        }
    )
    return {"outcomes": outcomes}


def _distinct(rests: list[dict]) -> list[dict]:
    """One entry per source: several passages of one document count once."""
    seen, kept = set(), []
    for ref in rests:
        key = (ref.get("kind"), ref.get("document_id"), ref.get("idea_id"), ref.get("url"))
        if key not in seen:
            seen.add(key)
            kept.append(ref)
    return kept


IDEA_REF = re.compile(r"^idea\s*(\d+)$", re.IGNORECASE)


def finish(state: RunState) -> dict:
    action = state.get("action") or {}
    passages = {p["id"]: p for o in state.get("outcomes", []) for p in o["passages"]}
    by_name = {s["name"].lower(): s["id"] for s in state["subjects"]}
    found = []
    for item in action.get("suggestions") or []:
        if not isinstance(item, dict) or not str(item.get("title") or "").strip():
            continue
        rests = []
        for ref in item.get("rests_on") or []:
            ref = str(ref).strip()
            if ref in passages:
                p = passages[ref]
                rests.append(
                    {
                        k: p.get(k)
                        for k in ("kind", "title", "url", "document_id", "idea_id", "where")
                    }
                )
            elif match := IDEA_REF.match(ref):
                rests.append(
                    {
                        "kind": "idea",
                        "idea_id": int(match.group(1)),
                        "title": "",
                        "url": "",
                        "document_id": None,
                        "where": "Archive",
                    }
                )
        subject = by_name.get(str(item.get("subject") or "").strip().lower())
        found.append(
            {
                "title": str(item["title"]).strip()[:300],
                "note": str(item.get("note") or "")[:3000],
                "reason": str(item.get("reason") or "")[:500],
                "rests_on": _distinct(rests)[:10],
                "subject_id": subject
                if subject
                else (state["subjects"][0]["id"] if len(state["subjects"]) == 1 else None),
            }
        )
    if not found:
        raise ModelError(
            "The Model wrote no usable Suggestions. Try again, or choose another "
            "Model for Suggestions on the Models page.",
            code="bad_answer",
            retry=True,
            action=("Open Models", "/models"),
        )
    return {"suggestions": found[:MAX_SUGGESTIONS]}


def build(checkpointer):
    graph = StateGraph(RunState)
    graph.add_node("decide", decide)
    graph.add_node("act", act)
    graph.add_node("finish", finish)
    graph.add_edge(START, "decide")
    graph.add_conditional_edges("decide", route, {"act": "act", "finish": "finish"})
    graph.add_edge("act", "decide")
    graph.add_edge("finish", END)
    return graph.compile(checkpointer=checkpointer)
