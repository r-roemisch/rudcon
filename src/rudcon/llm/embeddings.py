"""Embeddings: turning text into vectors, so the Knowledge base can be searched by meaning.

Every call checks the monthly cap first and is written to the spending ledger afterwards,
failed or not (docs/SPEC.md, rule 8).
"""

from __future__ import annotations

import math
from typing import Protocol

from rudcon import spending
from rudcon.config import get_settings
from rudcon.db import session_scope
from rudcon.llm.openrouter import ModelError, OpenRouter, get_openrouter


class Embedder(Protocol):
    model: str

    async def embed(self, texts: list[str], *, purpose: str) -> list[list[float]]: ...


class OpenRouterEmbedder:
    def __init__(self, gateway: OpenRouter, model: str, price_per_mtok: float) -> None:
        self._gateway = gateway
        self.model = model
        self._price = price_per_mtok

    async def embed(self, texts: list[str], *, purpose: str) -> list[list[float]]:
        if not texts:
            return []
        with session_scope() as db:
            spending.ensure_within_cap(db)
        try:
            data = await self._gateway.post(
                "/embeddings", {"model": self.model, "input": texts}, model=self.model
            )
            vectors = _vectors(data, len(texts))
        except ModelError as error:
            with session_scope() as db:
                spending.record_call(
                    db, task="embedding", purpose=purpose, model=self.model,
                    provider="openrouter", ok=False, error=error.message,
                )  # fmt: skip
            raise
        usage = data.get("usage") or {}
        tokens = int(usage.get("prompt_tokens") or usage.get("total_tokens") or 0)
        cost = usage.get("cost")
        with session_scope() as db:
            spending.record_call(
                db,
                task="embedding",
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


def get_embedder() -> Embedder:
    """The embedding Model from the settings. Raises NoKey without the OpenRouter key."""
    settings = get_settings()
    return OpenRouterEmbedder(
        get_openrouter("Search by meaning"),
        settings.embedding_model,
        settings.embedding_price_per_mtok,
    )
