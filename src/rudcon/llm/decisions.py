"""Decision Models: the ones that answer typed questions with probabilities and write no
reasons (Jev, GPT-6 Luna Decisions). Called through OpenRouter's decisions endpoint, which
is marked alpha (docs/SPEC.md, sections 6.3 and 15).

One request carries every question. Each question is answered on its own, against the same
`state`: the material the Model reads. The question types used here, as read on
openrouter.ai and docs.typesafe.ai on 19 November 2026:

- "score": `criteria` is an ordered list of level descriptions. The answer gives `score`
  (the probability-weighted level, counted from 0), `confidence`, and `probabilities` per
  level.
- "noul": a yes-or-no question. The answer gives `noul`, the probability of yes.
- Any question may come back as {"type": "refusal"}; the others still stand.

Every call checks the monthly cap first and is written to the spending ledger afterwards.
"""

from __future__ import annotations

from dataclasses import dataclass

from rudcon import spending
from rudcon.db import ledger_scope, session_scope
from rudcon.llm import providers, tasks
from rudcon.llm.openrouter import ModelError


@dataclass(frozen=True, slots=True)
class Decision:
    answers: dict[str, dict]
    model: str
    cost_usd: float | None


async def decide(task: str, state, questions: dict[str, dict], *, purpose: str) -> Decision:
    """Ask a task's decision Model these questions about `state`."""
    with session_scope() as db:
        current = tasks.setting(db, task)
    spec = current.model
    if spec.kind != "decision":
        raise ModelError(f"{current.task.name} needs a decision Model.", code="wrong_kind")
    with ledger_scope() as db:
        spending.ensure_within_cap(db)
    gateway = providers.gateway(spec, what=f"The Judge ({spec.name})")
    payload = {"model": spec.id, "state": state, "questions": questions}
    try:
        data = await gateway.post("/alpha/decisions", payload, model=spec.id)
    except ModelError as error:
        with ledger_scope() as db:
            spending.record_call(db, task=task, purpose=purpose, model=spec.id,
                                 provider=spec.provider, ok=False, error=error.message)  # fmt: skip
        raise
    usage = data.get("usage") or {}
    cost = usage.get("cost")
    answers = data.get("answers")
    with ledger_scope() as db:
        spending.record_call(
            db,
            task=task,
            purpose=purpose,
            model=spec.id,
            provider=spec.provider,
            input_tokens=int(usage.get("input_tokens") or 0),
            output_tokens=int(usage.get("output_tokens") or 0),
            cost_usd=float(cost) if isinstance(cost, int | float) else None,
            price_in_per_mtok=spec.price_in,
            ok=isinstance(answers, dict),
        )
    if not isinstance(answers, dict):
        raise ModelError(
            f"{spec.name} answered without decisions. The decisions endpoint is in alpha and "
            "may have changed; the Judge is unavailable until it answers again.",
            code="bad_answer",
            retry=True,
        )
    return Decision(answers=answers, model=spec.id, cost_usd=cost)
