"""Language Models: the ones that write.

`complete` runs one task's Model on a list of messages. Every call checks the monthly cap
first and is written to the spending ledger afterwards, failed or not, with the tokens the
Model spent thinking.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass

from rudcon import spending, tracing
from rudcon.db import ledger_scope, session_scope
from rudcon.llm import providers, tasks
from rudcon.llm.catalogue import ModelSpec
from rudcon.llm.openrouter import Charge, ModelError

Message = dict[str, str]  # {"role": "system" | "user" | "assistant", "content": "..."}


@dataclass(frozen=True, slots=True)
class Completion:
    text: str
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float | None
    # True when the Model stopped at the length limit.
    truncated: bool


# A call sent without a length limit that got no answer is counted as if it wrote this much.
UNSET_LIMIT = 4000


async def complete(
    task: str,
    messages: list[Message],
    *,
    purpose: str,
    json_mode: bool = False,
    max_tokens: int | None = None,
) -> Completion:
    """Run a task's Model on these messages."""
    with session_scope() as db:
        current = tasks.setting(db, task)
    if current.task.kind != "language":
        raise ModelError(f"{current.task.name} is not done by a language Model.", code="wrong_kind")
    return await call(
        current.model,
        messages,
        task=task,
        purpose=purpose,
        temperature=current.temperature,
        max_tokens=max_tokens or current.max_tokens,
        json_mode=json_mode,
    )


async def call_as(
    task: str,
    spec: ModelSpec,
    messages: list[Message],
    *,
    purpose: str,
    json_mode: bool = False,
    on_text: Callable[[str], None] | None = None,
) -> Completion:
    """Run a task on a Model chosen for this call (the chat's per-message choice, the Model
    a Suggestion run started with), keeping the task's temperature and length limit from
    the Models page. With `on_text` the answer is read while it is written."""
    with session_scope() as db:
        current = tasks.setting(db, task)
    return await call(
        spec,
        messages,
        task=task,
        purpose=purpose,
        temperature=current.temperature,
        max_tokens=current.max_tokens,
        json_mode=json_mode,
        on_text=on_text,
    )


async def call(
    spec: ModelSpec,
    messages: list[Message],
    *,
    task: str,
    purpose: str,
    temperature: float | None = None,
    max_tokens: int | None = None,
    json_mode: bool = False,
    on_text: Callable[[str], None] | None = None,
) -> Completion:
    """One call to a language Model from the catalogue. With `on_text` the answer is read
    while it is written: `on_text` gets the text so far each time more of it arrives. The
    Model is sent the same either way, and the call is checked, counted and traced the
    same."""
    with ledger_scope() as db:
        spending.ensure_within_cap(db)
    gateway = providers.gateway(spec, what=f"Calling {spec.name}")
    payload: dict = {
        "model": spec.id,
        "messages": messages,
        # Ask OpenRouter to report what the call cost.
        "usage": {"include": True},
    }
    if temperature is not None and spec.temperature:
        payload["temperature"] = temperature
    if max_tokens:
        payload["max_tokens"] = max_tokens
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    likely = spending.likely_cost(
        len(json.dumps(messages)), max_tokens or UNSET_LIMIT, spec.price_in, spec.price_out
    )
    charge = Charge(task, purpose, spec.provider, likely)
    try:
        if on_text is None:
            data = await gateway.post("/v1/chat/completions", payload, model=spec.id, charge=charge)
        else:
            data = await gateway.post_stream(
                "/v1/chat/completions", payload, model=spec.id, charge=charge, on_text=on_text
            )
    except ModelError as error:
        tracing.record_call(task, purpose, spec.id, messages, "", 0, 0, None, error.message)
        raise

    choices = data.get("choices") or []
    choice = choices[0] if choices and isinstance(choices[0], dict) else {}
    text = _text(choice.get("message", {}).get("content"))
    finish = choice.get("finish_reason")
    usage = data.get("usage") or {}
    input_tokens = int(usage.get("prompt_tokens") or 0)
    output_tokens = int(usage.get("completion_tokens") or 0)
    if on_text is not None and not usage and text:
        # A stream that ended without saying what it used is counted by its length, about
        # four characters a token, so the ledger and the monthly cap do not miss it.
        input_tokens = len(json.dumps(messages)) // 4
        output_tokens = max(1, len(text) // 4)
    thinking_tokens = _thinking_tokens(usage)
    cost = usage.get("cost")
    with ledger_scope() as db:
        call_row = spending.record_call(
            db,
            task=task,
            purpose=purpose,
            model=spec.id,
            provider=spec.provider,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            reasoning_tokens=thinking_tokens,
            cost_usd=float(cost) if isinstance(cost, int | float) else None,
            price_in_per_mtok=spec.price_in,
            price_out_per_mtok=spec.price_out,
            ok=bool(text),
            error="" if text else f"empty answer ({finish or 'no reason given'})",
        )
        cost_usd = call_row.cost_usd
    tracing.record_call(task, purpose, spec.id, messages, text, input_tokens, output_tokens,
                        cost_usd)  # fmt: skip
    if not text:
        if finish == "length":
            thought = f" It spent {thinking_tokens:,} of them thinking." if thinking_tokens else ""
            raise ModelError(
                f"{spec.name} used up its length limit before it answered. Raise the task's "
                f"length limit on the Models page.{thought}",
                code="too_short",
            )
        raise ModelError(f"{spec.name} answered with nothing.", code="empty_answer", retry=True)
    return Completion(
        text=text,
        model=spec.id,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cost_usd=cost_usd,
        truncated=finish == "length",
    )


def _thinking_tokens(usage: dict) -> int:
    """The output tokens the Model spent thinking, as OpenRouter reports them; 0 when none
    are reported."""
    details = usage.get("completion_tokens_details")
    if not isinstance(details, dict):
        return 0
    tokens = details.get("reasoning_tokens")
    return int(tokens) if isinstance(tokens, int | float) and tokens > 0 else 0


def _text(content) -> str:
    """The text of an answer, which some Models give as a list of parts."""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = [part.get("text", "") for part in content if isinstance(part, dict)]
        return "".join(parts).strip()
    return ""
