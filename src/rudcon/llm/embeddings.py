"""Embeddings: turning text into vectors, so the Knowledge base can be searched by meaning.

Every call checks the monthly cap first and is written to the spending ledger afterwards,
failed or not (docs/SPEC.md, rule 8).
"""

from __future__ import annotations

import math
from typing import Protocol

from rudcon import spending
from rudcon.db import ledger_scope, session_scope
from rudcon.llm.openrouter import Charge, ModelError, OpenRouter


class Embedder(Protocol):
    model: str

    async def embed(self, texts: list[str], *, purpose: str) -> list[list[float]]: ...


class OpenRouterEmbedder:
    def __init__(
        self, gateway: OpenRouter, model: str, price_per_mtok: float, *, task: str = "embedding"
    ) -> None:
        self._gateway = gateway
        self.model = model
        self._price = price_per_mtok
        self._task = task

    async def embed(self, texts: list[str], *, purpose: str) -> list[list[float]]:
        if not texts:
            return []
        with ledger_scope() as db:
            spending.ensure_within_cap(db)
        likely = spending.likely_cost(sum(map(len, texts)), 0, self._price, None)
        charge = Charge(self._task, purpose, "openrouter", likely)
        data = await self._gateway.post(
            "/v1/embeddings", {"model": self.model, "input": texts}, model=self.model, charge=charge
        )
        try:
            vectors = _vectors(data, len(texts))
        except ModelError as error:
            with ledger_scope() as db:
                spending.record_call(
                    db, task=self._task, purpose=purpose, model=self.model,
                    provider="openrouter", ok=False, error=error.message,
                )  # fmt: skip
            raise
        usage = data.get("usage") or {}
        tokens = int(usage.get("prompt_tokens") or usage.get("total_tokens") or 0)
        cost = usage.get("cost")
        with ledger_scope() as db:
            spending.record_call(
                db,
                task=self._task,
                purpose=purpose,
                model=self.model,
                provider="openrouter",
                input_tokens=tokens,
                cost_usd=float(cost) if isinstance(cost, int | float) else None,
                price_in_per_mtok=self._price,
            )
        return vectors


def _vectors(data: dict, expected: int) -> list[list[float]]:
    rows = data.get("data")
    if not isinstance(rows, list) or len(rows) != expected:
        raise ModelError(
            "The embedding Model answered with the wrong number of vectors.", code="bad_answer"
        )
    rows = sorted(rows, key=lambda row: row.get("index", 0) if isinstance(row, dict) else 0)
    vectors = []
    for row in rows:
        vector = row.get("embedding") if isinstance(row, dict) else None
        if (
            not isinstance(vector, list)
            or not vector
            or not all(isinstance(v, int | float) and math.isfinite(v) for v in vector)
        ):
            raise ModelError("The embedding Model answered with an unusable vector.",
                             code="bad_answer")  # fmt: skip
        vectors.append([float(v) for v in vector])
    if len({len(vector) for vector in vectors}) != 1:
        raise ModelError("The embedding Model answered with vectors of different lengths.",
                         code="bad_answer")  # fmt: skip
    return vectors


def current_model() -> str:
    """The embedding Model chosen on the Models page."""
    from rudcon.llm import tasks

    with session_scope() as db:
        return tasks.setting(db, "embedding").model.id


def get_embedder() -> Embedder:
    """The embedding Model chosen on the Models page. Raises NoKey without the OpenRouter
    key."""
    from rudcon.llm import providers, tasks

    with session_scope() as db:
        spec = tasks.setting(db, "embedding").model
    return OpenRouterEmbedder(
        providers.gateway(spec, what="Search by meaning"), spec.id, spec.price_in
    )
