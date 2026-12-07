"""The blind choice (docs/SPEC.md, section 17): pairs of drafts of the same Piece by two
different Models, for the Author to pick the one they would post without knowing which
Model wrote which."""

from __future__ import annotations

import random
from collections import defaultdict
from itertools import combinations


def model_pairs(models: list[str], n: int) -> list[tuple[str, str]]:
    """`n` pairs of different Models with each Model in about as many pairs as any other."""
    pairs = list(combinations(models, 2))
    if not pairs:
        return []
    chosen: list[tuple[str, str]] = []
    count = {m: 0 for m in models}
    while len(chosen) < n:
        pairs.sort(key=lambda p: (count[p[0]] + count[p[1]], chosen.count(p)))
        pair = pairs[0]
        chosen.append(pair)
        count[pair[0]] += 1
        count[pair[1]] += 1
    return chosen


def blind_pairs(rows: list[dict], n: int = 12, seed: int = 12) -> list[dict]:
    """12 pairs of drafts of the same Piece by two different Models, from C's drafts that
    keep their limits. Which draft comes first is random, and the Models' names are kept
    apart from the texts."""
    rng = random.Random(seed)
    drafts: dict[tuple[str, str], dict[str, dict]] = defaultdict(dict)
    for row in rows:
        if (
            row["part"] == "C"
            and row.get("status") == "done"
            and row["scores"].get("limits_and_parts")
        ):
            core, fmt = row["case_id"].split(":", 1)
            drafts[(core, fmt)][row["model"]] = row
    models = sorted({m for by_model in drafts.values() for m in by_model})
    pairs = []
    used: defaultdict[tuple, int] = defaultdict(int)
    for first, second in model_pairs(models, n):
        slots = [s for s, by_model in drafts.items() if first in by_model and second in by_model]
        if not slots:
            continue
        rng.shuffle(slots)
        slots.sort(key=lambda s: used[s])
        slot = slots[0]
        used[slot] += 1
        a, b = drafts[slot][first], drafts[slot][second]
        if rng.random() < 0.5:
            a, b = b, a
        pairs.append(
            {
                "pair": len(pairs) + 1,
                "core_text_id": slot[0],
                "format": slot[1],
                "format_name": a["input"]["format_name"],
                "core_title": a["input"]["core_title"],
                "texts": [a["output"]["text"], b["output"]["text"]],
                "models": [a["model"], b["model"]],
            }
        )
    return pairs
