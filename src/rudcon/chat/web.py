"""Searching the live web through OpenRouter's web search (docs/SPEC.md, section 6.1).

OpenRouter lets the Model choose the query, so each confirmed search is one small call of
its own whose only message is the search: the query the Author confirmed is the query that
runs. The plugin form is used with the Exa engine, which returns an excerpt of each page.
As read on openrouter.ai on 19 November 2026: Exa costs $0.007 per search with up to 10
results, plus the Model reading them; OpenRouter marks web search beta, and its newer
"server tool" form is documented for its Responses API only.
"""

from __future__ import annotations

from rudcon import spending
from rudcon.db import ledger_scope
from rudcon.llm import providers
from rudcon.llm.catalogue import load
from rudcon.llm.openrouter import ModelError

SEARCH_USD = 0.007
RESULTS = 5
# What reading the results costs the Model, as tokens: five excerpts of about 3,000
# characters, and a short note back.
READ_TOKENS_IN = 5000
READ_TOKENS_OUT = 300


def estimate(searches: int, model_id: str) -> float:
    """The expected cost of these searches, in USD."""
    spec = load().models.get(model_id)
    reading = 0.0
    if spec is not None:
        reading = (READ_TOKENS_IN * spec.price_in + READ_TOKENS_OUT * spec.price_out) / 1_000_000
    return round(searches * (SEARCH_USD + reading), 4)


async def search(query: str, model_id: str) -> list[dict]:
    """One web search. Returns the pages found: url, title and an excerpt."""
    spec = load().models.get(model_id)
    if spec is None or spec.kind != "language":
        raise ModelError("Web search needs a language Model.", code="wrong_kind")
    with ledger_scope() as db:
        spending.ensure_within_cap(db)
    gateway = providers.gateway(spec, what="Web search")
    payload = {
        "model": spec.id,
        "messages": [{"role": "user", "content": query}],
        "plugins": [{"id": "web", "engine": "exa", "max_results": RESULTS}],
        "max_tokens": READ_TOKENS_OUT,
        "usage": {"include": True},
    }
    try:
        data = await gateway.post("/v1/chat/completions", payload, model=spec.id)
    except ModelError as error:
        with ledger_scope() as db:
            spending.record_call(db, task="web_search", purpose="web search", model=spec.id,
                                 provider=spec.provider, ok=False, error=error.message)  # fmt: skip
        raise
    usage = data.get("usage") or {}
    tokens_in = int(usage.get("prompt_tokens") or 0)
    tokens_out = int(usage.get("completion_tokens") or 0)
    cost = usage.get("cost")
    if not isinstance(cost, int | float):
        cost = SEARCH_USD + (tokens_in * spec.price_in + tokens_out * spec.price_out) / 1e6
    message = ((data.get("choices") or [{}])[0] or {}).get("message") or {}
    found = []
    for note in message.get("annotations") or []:
        citation = note.get("url_citation") if isinstance(note, dict) else None
        if not isinstance(citation, dict) or not citation.get("url"):
            continue
        found.append({
            "url": str(citation["url"])[:2000],
            "title": str(citation.get("title") or citation["url"])[:300],
            "content": str(citation.get("content") or ""),
        })  # fmt: skip
    with ledger_scope() as db:
        spending.record_call(db, task="web_search", purpose="web search", model=spec.id,
                             provider=spec.provider, input_tokens=tokens_in,
                             output_tokens=tokens_out, cost_usd=float(cost))  # fmt: skip
    return found
