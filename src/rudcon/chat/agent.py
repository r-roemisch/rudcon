"""One turn of the chat (docs/SPEC.md, section 6.4), as a LangGraph loop:

    decide ──► act ──► decide ──► … ──► finish

Each `decide` is one call to the Model the Author picked: it either uses a Tool or answers.
A web search pauses the turn (`interrupt`) with the planned searches and their cost, until
the Author confirms, edits or skips them. The turn is saved after every step (rudcon.chat
.service), so one cut off by a restart can be resumed or discarded.

The Model never changes the Core text. Wording it proposes comes back as passages to
insert, and the Author decides.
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

MAX_STEPS = 6
HISTORY = 10
HISTORY_CHARS = 2500
OUT_OF_STEPS = "I could not finish looking into this in the steps I have. Ask again, more narrowly."
UNUSABLE = (
    "The Model answered twice in a form Rudcon could not use. Ask again, or choose another "
    "Model for this message."
)
# A citation as the chat writes it: [P2], or several at once, [P1, W3].
CITATION = re.compile(r"(\s?)\[([PW]\d+(?:\s*,\s*[PW]\d+)*)\]")


class TurnState(TypedDict, total=False):
    # A Council seat the Author addressed, speaking from its stance, or None.
    speaker: dict | None
    lessons: list[str]
    idea_id: int
    model: str
    tools: list[str]
    request: str
    selection: str
    history: list[dict]
    context: dict
    fence: str
    outcomes: list[dict]
    action: dict
    steps: int
    reply: str
    sources: list[dict]
    inserts: list[dict]


def _fence(state: TurnState) -> tools.Fence:
    fence = tools.Fence()
    fence.tag = state["fence"]
    return fence


def _uses(state: TurnState, key: str) -> int:
    return sum(1 for outcome in state.get("outcomes", []) if outcome["tool"] == key)


def _available(state: TurnState) -> list[tools.Tool]:
    if state.get("steps", 0) >= MAX_STEPS - 1:
        return []
    return [
        tools.TOOLS[key]
        for key in state.get("tools", [])
        if key in tools.TOOLS and _uses(state, key) < tools.TOOLS[key].uses_per_turn
    ]


def messages(state: TurnState) -> list[dict]:
    fence = _fence(state)
    available = _available(state)
    rules = [
        "You are the writing partner in Rudcon's Content Workshop. The author is writing a "
        "Core text: the whole thought behind a piece of content, from which posts, videos and "
        "articles are made. You help them make it better: more ideas, different perspectives, "
        "nothing boring, and real value for the reader.",
        *(
            [
                f"You speak as {state['speaker']['name']}, a seat of the author's Council: "
                f"{state['speaker']['stance']}"
            ]
            if state.get("speaker")
            else []
        ),
        "",
        "How you work:",
        "- You never change the Core text. When you propose wording the author could use, put "
        'it in "insert"; the author decides whether to insert it.',
        "- Use a Tool when you need facts you do not have, one Tool per step.",
        "- Facts come only from what the Tools found. Every fact, number, name, quote, finding "
        "or example you state must be in a passage, cited by its id, like [P2] or [W1]. List "
        'the ids you relied on in "used"; leave out passages that did not help.',
        "- Say no more than the passages say: do not widen a finding, add a number, or credit a "
        "source with what it does not say. When the passages do not answer the question, say "
        "so plainly instead of filling the gap.",
        '- If you add something from your own general knowledge, mark it as such ("From '
        'general knowledge, not your sources: ...") and keep it short. Never present it as '
        "what a source says.",
        "- Keep your advice apart from what the sources say: first what the sources say, with "
        "citations; then, marked as your suggestion, what you would do with it in the Core "
        "text.",
        "- Answer plainly and directly, in the language the author writes in, without "
        "flattery. Wording you propose follows the author's Voice guide, and any fact in it "
        "follows the rules above.",
        f"- {fence.rule}",
        "",
    ]
    if state.get("lessons"):
        rules += [fence.own_rule, lesson_rules.as_rules(state["lessons"], fence), ""]
    if available:
        rules.append("Tools you may use now:")
        rules += [f"- {tool.key}: {tool.what}" for tool in available]
    else:
        rules.append("No Tools are available now: answer with what you have.")
    rules += [
        "",
        "Answer with one JSON object and nothing else, in one of these forms:",
        '{"use": "<tool>", "input": {}}, where "input" holds what the Tool takes, as said above'
        if available
        else "",
        '{"answer": "<your answer to the author>", "used": ["P1"], '
        '"insert": [{"label": "<what it is>", "text": "<the passage>"}]}',
    ]
    context = state["context"]
    parts = [
        fence.wrap("the Idea", json.dumps(context["idea"], ensure_ascii=False)),
        fence.wrap("the author's Subjects", json.dumps(context["subjects"], ensure_ascii=False)),
        fence.wrap("the author's Voice guide", context["voice"] or "(none written yet)"),
        fence.wrap("the Core text as it is now", context["core_text"] or "(empty)"),
    ]
    if state.get("selection"):
        parts.append(fence.wrap("the passage the author selected", state["selection"]))
    history = state.get("history", [])[-HISTORY:]
    if history:
        lines = [
            f"{'Author' if m['role'] == 'author' else 'You'}: {m['text'][:HISTORY_CHARS]}"
            for m in history
        ]
        # Earlier answers may repeat what a web page or document said: material, like them.
        parts.append(fence.wrap("the conversation so far", "\n\n".join(lines)))
    for outcome in state.get("outcomes", []):
        parts.append(fence.wrap(tools.label(outcome), outcome["text"]))
    parts.append(f"The author's message:\n{state['request']}")
    if not available and state.get("outcomes"):
        parts.append("Answer now with what you have.")
    return [
        {"role": "system", "content": "\n".join(line for line in rules if line is not None)},
        {"role": "user", "content": "\n\n".join(parts)},
    ]


async def _call(state: TurnState, asked: list[dict]) -> str:
    spec = load().models.get(state["model"])
    if spec is None or spec.kind != "language":
        raise ModelError("The chat needs a language Model.", code="wrong_kind")
    answer = await language.call_as("chat", spec, asked, purpose="chat", json_mode=True)
    return answer.text


def _action(text: str) -> dict:
    """The Model's JSON object, in one of its two forms. Raises ValueError saying what is
    wrong."""
    action = json_object(text)
    answer, use = action.get("answer"), action.get("use")
    if (isinstance(answer, str) and answer.strip()) or (isinstance(use, str) and use.strip()):
        return action
    raise ValueError('it has neither an "answer" nor a Tool to "use"')


def _words(text: str) -> str:
    """An answer given in plain words, kept as the answer; a JSON object in neither form
    is not one."""
    try:
        json_object(text)
    except ValueError:
        return text.strip()
    return ""


async def decide(state: TurnState) -> dict:
    asked = messages(state)
    text = await _call(state, asked)
    try:
        action = _action(text)
    except ValueError as problem:
        # One repair attempt (section 9, rule 5); then plain words are taken as the answer.
        retry = await _call(state, tools.repair_request(asked, _fence(state), str(problem), text))
        try:
            action = _action(retry)
        except ValueError:
            action = {"answer": _words(retry) or _words(text) or UNUSABLE}
    return {"action": action, "steps": state.get("steps", 0) + 1}


def searches_the_web_next(state: TurnState) -> bool:
    """Whether `act`, run from this state, is the web search: the step that waits for the
    Author's confirmation before anything is paid for."""
    return str((state.get("action") or {}).get("use")) == "web_search"


def route(state: TurnState) -> str:
    action = state.get("action") or {}
    if "answer" in action or "use" not in action:
        return "finish"
    if state.get("steps", 0) >= MAX_STEPS:
        return "finish"
    return "act"


async def act(state: TurnState) -> dict:
    action = state["action"]
    key = str(action.get("use"))
    given = action.get("input") if isinstance(action.get("input"), dict) else {}
    outcomes = list(state.get("outcomes", []))
    if key not in {tool.key for tool in _available(state)}:
        text = f"The Tool {key!r} is not available now. Answer, or use another Tool."
        outcomes.append({"tool": key, "input": given, "text": text, "trail": "", "passages": []})
        return {"outcomes": outcomes}
    numbered = sum(len(o["passages"]) for o in outcomes) + 1
    try:
        if key == "knowledge_base":
            found = await tools.knowledge_base(state["idea_id"], given.get("query", ""), numbered)
        elif key == "archive":
            read = given.get("read")
            found = tools.archive(int(read) if isinstance(read, int | str) and str(read).isdigit()
                                  else None)  # fmt: skip
        elif key == "statistics":
            found = tools.statistics()
        elif key == "ideas":
            found = tools.ideas()
        else:  # web_search: the Author confirms first
            planned = [str(s)[:200] for s in given.get("searches") or [] if str(s).strip()]
            planned = planned[: tools.MAX_SEARCHES] or [state["request"][:200]]
            decision = interrupt({
                "searches": planned, "estimated_usd": web.estimate(len(planned), state["model"]),
            })  # fmt: skip
            searches = [s for s in (decision or {}).get("searches") or [] if s.strip()]
            if (decision or {}).get("skip") or not searches:
                searches = []
                found = tools.Outcome("The author chose not to search the web. Answer with what "
                                      "you have.", "Skipped the web search")  # fmt: skip
            else:
                found = await tools.web_search(searches, state["model"], numbered)
            given = tools.searched_as(searches)
    except RudconError as failure:
        found = tools.Outcome(f"The Tool failed: {failure.message}", f"{key} failed")
    outcomes.append({"tool": key, "input": given, "text": found.text, "trail": found.trail,
                     "passages": found.passages})  # fmt: skip
    return {"outcomes": outcomes}


def _only_received(text: str, received: set[str]) -> str:
    """The text with citations of passages this turn never received taken out, so an
    answer cannot show a source that does not exist."""

    def keep(match: re.Match) -> str:
        cited = [i.strip() for i in match.group(2).split(",")]
        kept = [i for i in cited if i in received]
        return f"{match.group(1)}[{', '.join(kept)}]" if kept else ""

    return CITATION.sub(keep, text)


def _cited(text: str) -> set[str]:
    return {i.strip() for m in CITATION.finditer(text) for i in m.group(2).split(",")}


def finish(state: TurnState) -> dict:
    action = state.get("action") or {}
    reply = action.get("answer")
    if not isinstance(reply, str) or not reply.strip():
        reply = OUT_OF_STEPS
    passages = [p for o in state.get("outcomes", []) for p in o["passages"]]
    received = {p["id"] for p in passages}
    reply = _only_received(reply, received)
    inserts = [
        {"label": str(item.get("label") or "A passage")[:120],
         "text": _only_received(item["text"], received).strip()}
        for item in action.get("insert") or []
        if isinstance(item, dict) and isinstance(item.get("text"), str) and item["text"].strip()
    ][:5]  # fmt: skip
    # The sources are the passages the answer relied on: listed in "used", or cited.
    used = {str(u) for u in action.get("used") or [] if isinstance(u, str | int)}
    used |= _cited(reply) | {i for item in inserts for i in _cited(item["text"])}
    sources = [p for p in passages if p["id"] in used]
    return {"reply": reply.strip(), "sources": sources, "inserts": inserts}


def build(checkpointer):
    graph = StateGraph(TurnState)
    graph.add_node("decide", decide)
    graph.add_node("act", act)
    graph.add_node("finish", finish)
    graph.add_edge(START, "decide")
    graph.add_conditional_edges("decide", route, {"act": "act", "finish": "finish"})
    graph.add_edge("act", "decide")
    graph.add_edge("finish", END)
    return graph.compile(checkpointer=checkpointer)
