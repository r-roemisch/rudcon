"""What a chat answer has done and written so far, while its turn still runs (docs/SPEC.md,
section 6.4): the Tools it has used, each as one line, and the answer as far as the Model has
written it. The chat's screen looks at this while it waits, so the Author sees an answer come
instead of a wait.

It is kept in memory only. A restart loses it and nothing else: the turn itself is saved
after every step (rudcon.chat.service), and the finished answer is what is stored.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field


@dataclass(slots=True)
class Live:
    """One answer in the making."""

    # What each Tool used in this run of the turn did, one line each, in order.
    steps: list[str] = field(default_factory=list)
    # The answer as far as it is written; empty while the Model decides on a Tool.
    text: str = ""
    # The Tool in use right now, by its key; empty between Tools.
    tool: str = ""


# The answer the running turn belongs to. LangGraph runs a turn's steps in tasks of their own,
# which take this value along.
_answer: ContextVar[int | None] = ContextVar("rudcon_chat_answer", default=None)
_live: dict[int, Live] = {}


@contextmanager
def following(answer_id: int) -> Iterator[None]:
    """While this block runs, the steps and the words of the turn inside it are kept for
    this answer."""
    _live[answer_id] = Live()
    token = _answer.set(answer_id)
    try:
        yield
    finally:
        _answer.reset(token)
        _live.pop(answer_id, None)


def followed() -> bool:
    """Whether a turn is being followed here: only then is its answer asked for as a
    stream."""
    return _answer.get() in _live


def of(answer_id: int) -> Live | None:
    """What this answer has done and written so far, or None when no turn of it runs."""
    return _live.get(answer_id)


def using(tool: str) -> None:
    """A Tool is being used now."""
    now = _live.get(_answer.get() or 0)
    if now is not None:
        now.tool = tool


def step(trail: str) -> None:
    """A Tool was used: its line for the Author."""
    now = _live.get(_answer.get() or 0)
    if now is not None:
        now.tool = ""
        if trail:
            now.steps.append(trail)


def writing(raw: str) -> None:
    """The Model's answer as far as it has arrived: the JSON object it answers with, still
    being written."""
    now = _live.get(_answer.get() or 0)
    if now is not None:
        now.text = answer_so_far(raw)


def answer_so_far(raw: str) -> str:
    """The text of "answer" in a JSON object that is still being written, as far as it has
    come. Empty while the object has no "answer", which is also the case when the Model is
    asking for a Tool."""
    start = raw.find("{")
    if start < 0:
        return ""
    i, depth = start + 1, 1
    while i < len(raw):
        char = raw[i]
        if char == '"':
            end = _string_end(raw, i)
            if depth == 1 and end > 0 and raw[i + 1 : end] == "answer":
                after = _past_space(raw, end + 1)
                if raw[after : after + 1] == ":":
                    value = _past_space(raw, after + 1)
                    return _written(raw, value + 1) if raw[value : value + 1] == '"' else ""
            if end < 0:
                return ""
            i = end + 1
            continue
        if char in "{[":
            depth += 1
        elif char in "}]":
            depth -= 1
            if depth == 0:
                return ""
        i += 1
    return ""


def _past_space(raw: str, at: int) -> int:
    while at < len(raw) and raw[at] in " \t\r\n":
        at += 1
    return at


def _string_end(raw: str, opening: int) -> int:
    """Where the JSON string that opens at `opening` closes, or -1 while it is unfinished."""
    i = opening + 1
    while i < len(raw):
        if raw[i] == "\\":
            i += 2
            continue
        if raw[i] == '"':
            return i
        i += 1
    return -1


def _written(raw: str, first: int) -> str:
    """The JSON string whose first character is at `first`, read as far as it is whole: up
    to its closing quote, or to the end with a half-written escape left off."""
    i = first
    while i < len(raw):
        char = raw[i]
        if char == '"':
            break
        if char == "\\":
            if i + 1 >= len(raw):
                break
            if raw[i + 1] == "u":
                if i + 6 > len(raw):
                    break
                i += 6
            else:
                i += 2
            continue
        i += 1
    try:
        text = json.loads(f'"{raw[first:i]}"', strict=False)
    except ValueError:
        return ""
    if not isinstance(text, str):
        return ""
    # Half of a character written as two escapes: its other half has not arrived yet.
    while text and 0xD800 <= ord(text[-1]) <= 0xDFFF:
        text = text[:-1]
    return text
