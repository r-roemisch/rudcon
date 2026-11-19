"""The Model check: does each Model in the catalogue answer with this OpenRouter account?

An account's privacy settings can refuse a Model's providers, and Models get retired. The
check sends each Model one very short request (lifted from the first Rudcon), records it in
the ledger under the task "check", and keeps the result so the Models page can show it.
The monthly cap applies.
"""

from __future__ import annotations

import asyncio

from rudcon import settings_store, spending
from rudcon.db import ledger_scope, session_scope
from rudcon.errors import RudconError
from rudcon.llm import language, providers
from rudcon.llm.catalogue import ModelSpec, load
from rudcon.llm.embeddings import OpenRouterEmbedder
from rudcon.llm.openrouter import ModelError
from rudcon.tables import utcnow

RESULTS_KEY = "model_checks"
# Room enough for a Model that reasons before it answers.
CHECK_TOKENS = 200
# How many checks run at the same time.
AT_ONCE = 4


async def _check_language(spec: ModelSpec) -> str:
    try:
        await language.call(
            spec,
            [{"role": "user", "content": "Reply with the single word OK."}],
            task="check",
            purpose="model check",
            max_tokens=CHECK_TOKENS,
        )
    except ModelError as error:
        if error.code == "too_short":
            return "Answers; it reasons before it replies."
        raise
    return "Answers."


async def _check_embedding(spec: ModelSpec) -> str:
    embedder = OpenRouterEmbedder(
        providers.gateway(spec, what="The Model check"), spec.id, spec.price_in, task="check"
    )
    await embedder.embed(["OK"], purpose="model check")
    return "Answers."


async def _check_decision(spec: ModelSpec) -> str:
    with ledger_scope() as db:
        spending.ensure_within_cap(db)
    gateway = providers.gateway(spec, what="The Model check")
    payload = {
        "model": spec.id,
        "state": "Rudcon is checking that this Model answers.",
        "questions": {"check": {"type": "noul", "instructions": "Is this text a check message?"}},
    }
    try:
        data = await gateway.post("/alpha/decisions", payload, model=spec.id)
    except ModelError as error:
        with ledger_scope() as db:
            spending.record_call(db, task="check", purpose="model check", model=spec.id,
                                 provider=spec.provider, ok=False, error=error.message)  # fmt: skip
        raise
    usage = data.get("usage") or {}
    cost = usage.get("cost")
    with ledger_scope() as db:
        spending.record_call(
            db,
            task="check",
            purpose="model check",
            model=spec.id,
            provider=spec.provider,
            input_tokens=int(usage.get("input_tokens") or 0),
            output_tokens=int(usage.get("output_tokens") or 0),
            cost_usd=float(cost) if isinstance(cost, int | float) else None,
            price_in_per_mtok=spec.price_in,
        )
    if not isinstance(data.get("answers"), dict) or "check" not in data["answers"]:
        raise ModelError(f"{spec.name} answered without a decision.", code="bad_answer")
    return "Answers."


_CHECKS = {"language": _check_language, "embedding": _check_embedding, "decision": _check_decision}


async def check_one(spec: ModelSpec) -> dict:
    try:
        message = await _CHECKS[spec.kind](spec)
        ok = True
    except spending.SpendingCapReached:
        raise
    except RudconError as error:
        message, ok = error.message, False
    result = {"ok": ok, "message": message, "at": utcnow().isoformat(timespec="seconds") + "Z"}
    with session_scope() as db:
        results = dict(settings_store.get(db, RESULTS_KEY) or {})
        results[spec.id] = result
        settings_store.put(db, RESULTS_KEY, results)
    return {"model": spec.id, **result}


async def check(model_ids: list[str] | None = None) -> list[dict]:
    """Check the given Models, or all of them. Stops early, with the cap's message, when the
    monthly cap is reached."""
    catalogue = load()
    specs = [catalogue.models[m] for m in (model_ids or catalogue.models) if m in catalogue.models]
    gate = asyncio.Semaphore(AT_ONCE)

    async def guarded(spec: ModelSpec) -> dict:
        async with gate:
            return await check_one(spec)

    return list(await asyncio.gather(*(guarded(spec) for spec in specs)))


def last_results() -> dict[str, dict]:
    with session_scope() as db:
        return dict(settings_store.get(db, RESULTS_KEY) or {})
