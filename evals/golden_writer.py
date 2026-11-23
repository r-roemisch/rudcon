"""The writer of the Golden set: the Model that drafts what needs writing, called through
Rudcon's own gateway in the copy, and asked once more when a call fails, comes back empty, or
is cut off at its length limit."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from rudcon.errors import RudconError
from rudcon.llm import language
from rudcon.llm.catalogue import load
from rudcon.llm.openrouter import ModelError

WRITER = "anthropic/claude-opus-5.5"

Writer = Callable[[str, list[dict], str, bool, int], Awaitable[str]]


async def rudcon_writer(
    model: str, messages: list[dict], purpose: str, json_mode: bool, max_tokens: int
) -> str:
    """The writer, called through Rudcon's own gateway in the copy, so its cost is in the
    copy's ledger and the case's log like any other call. An answer cut off at the length
    limit is a failure: a text that stops mid-sentence is no case."""
    spec = load().models[model]
    answer = await language.call(
        spec,
        messages,
        task="evaluation",
        purpose=purpose[:80],
        json_mode=json_mode,
        max_tokens=max_tokens,
    )
    if answer.truncated:
        raise ModelError(
            f"{spec.name} was cut off at its length limit of {max_tokens} tokens.", code="cut_off"
        )
    return answer.text


def robust(write: Writer, log: Callable[[str], None]) -> Writer:
    """The writer, asked once more when a call fails, comes back empty or is cut off, with
    twice the room to answer; after a second failure it gives "", and the case is skipped or
    made without it."""

    async def again(model, messages, purpose, json_mode, max_tokens) -> str:
        for attempt, limit in enumerate((max_tokens, max_tokens * 2)):
            try:
                text = await write(model, messages, purpose, json_mode, limit)
            except RudconError as error:  # a budget stop is not one: it ends the command
                log(f"   the writer failed ({error.message}){'; once more' if not attempt else ''}")
                continue
            if text.strip():
                return text
        return ""

    return again
