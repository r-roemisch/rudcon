"""The shipped and the improved versions of three prompts (docs/SPEC.md, section 17,
"Prompts"; the chat's added for the re-run of part B).

`shipped` is what Rudcon uses today. `improved` is a rewrite in evals/prompts/, run against
the Golden set so the better one can be kept later. The improved versions change only the
instructions; while one is in use, it replaces the shipped one in this process alone.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from string import Template

from rudcon import pieces
from rudcon.chat import agent as chat_agent
from rudcon.suggest import agent as suggest_agent

PROMPTS = Path(__file__).parent / "prompts"
VARIANTS = ("shipped", "improved")
WEB_LINE = (
    "\n- Web search is ticked: plan up to three searches and use web_search before you write "
    "the Suggestions. The author sees them first."
)


def improved(name: str) -> Template:
    return Template((PROMPTS / f"{name}.improved.txt").read_text(encoding="utf-8"))


@contextmanager
def adapt_prompt(variant: str) -> Iterator[None]:
    """Drafting Pieces with this version of src/rudcon/prompts/adapt_system.txt."""
    if variant == "shipped":
        yield
        return
    real = pieces.prompt

    def prompt(name: str) -> Template:
        return improved("adapt_system") if name == "adapt_system" else real(name)

    pieces.prompt = prompt
    try:
        yield
    finally:
        pieces.prompt = real


def improved_suggest_messages(state) -> list[dict]:
    """The Suggestion run's messages, as rudcon.suggest.agent.messages builds them, with the
    improved instructions in place of the shipped ones."""
    fence = suggest_agent._fence(state)
    available = suggest_agent._available(state)
    rules = (
        improved("suggest_system")
        .substitute(
            web_line=WEB_LINE if suggest_agent._web_owed(state) else "",
            max_suggestions=suggest_agent.MAX_SUGGESTIONS,
            fence_rule=fence.rule,
        )
        .rstrip()
        .split("\n")
    )
    rules.append("")
    if state.get("lessons"):
        rules += [
            fence.own_rule,
            suggest_agent.lesson_rules.as_rules(state["lessons"], fence),
            "",
        ]
    if available:
        rules.append("Tools you may use now:")
        rules += [f"- {tool.key}: {tool.what}" for tool in available]
    else:
        rules.append("No Tools are available now: write the Suggestions.")
    rules += [
        "",
        "Answer with one JSON object and nothing else, in one of these forms:",
        *([suggest_agent.USE_FORM] if available else []),
        '{"suggestions": [{"title": "...", "note": "...", "reason": "...", '
        '"rests_on": ["W1", "Idea 12"], "subject": "<Subject name>"}]}',
    ]
    subjects = [{"name": s["name"], "covers": s["covers"]} for s in state["subjects"]]
    parts = [fence.wrap("the author's Subjects", json.dumps(subjects, ensure_ascii=False))]
    for outcome in state.get("outcomes", []):
        parts.append(fence.wrap(suggest_agent.tools.label(outcome), outcome["text"]))
    parts.append(
        "Find Suggestions for the author."
        if not available or not state.get("outcomes")
        else "Use another Tool, or write the Suggestions."
    )
    return [
        {"role": "system", "content": "\n".join(rules)},
        {"role": "user", "content": "\n\n".join(parts)},
    ]


@contextmanager
def suggest_prompt(variant: str) -> Iterator[None]:
    """Suggestion runs with this version of the instructions in rudcon.suggest.agent."""
    if variant == "shipped":
        yield
        return
    real = suggest_agent.messages
    suggest_agent.messages = improved_suggest_messages
    try:
        yield
    finally:
        suggest_agent.messages = real


# The chat's messages as Rudcon builds them, kept before any version replaces them.
_SHIPPED_CHAT = chat_agent.messages


def improved_chat_messages(state) -> list[dict]:
    """The chat's messages with the improved "How you work" rules. Everything else, the
    Tools, the JSON forms and the author's material, is exactly as Rudcon builds it."""
    shipped = _SHIPPED_CHAT(state)
    system = shipped[0]["content"]
    rule = f"- {chat_agent._fence(state).rule}"
    start, end = system.index("How you work:"), system.index(rule) + len(rule)
    block = improved("chat_system").substitute(fence_rule=chat_agent._fence(state).rule).strip()
    return [{**shipped[0], "content": system[:start] + block + system[end:]}, shipped[1]]


@contextmanager
def chat_prompt(variant: str) -> Iterator[None]:
    """Chat turns with this version of the instructions in rudcon.chat.agent."""
    if variant == "shipped":
        yield
        return
    real = chat_agent.messages
    chat_agent.messages = improved_chat_messages
    try:
        yield
    finally:
        chat_agent.messages = real
