"""Calibration (docs/SPEC.md, section 6.8): from the Author's corrections, per decision
Model, a proposal for where the line between "sure" and "unsure" should sit. The Author
accepts or declines it; nothing changes by itself.

A level counts as right when it is within half a level of the Author's; a percentage when
it is within 15 points. The proposed line is the lowest confidence at which at least 80% of
the corrected answers were right, judged on at least five corrections.
"""

from __future__ import annotations

import json
from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from rudcon import settings_store
from rudcon.errors import RudconError
from rudcon.judge.service import DEFAULT_LINE, line_for, line_key
from rudcon.llm.catalogue import load
from rudcon.tables import Feedback

MIN_CORRECTIONS = 5
RIGHT_SHARE = 0.8
DECLINED_KEY = "judge:declined"
STEPS = [round(0.3 + 0.05 * n, 2) for n in range(14)]  # 0.30 … 0.95


def _right(kind: str, judged: float, corrected: float) -> bool:
    return abs(judged - corrected) <= (15 if kind == "percent" else 0.5)


def _line_value(kind: str, confidence_line: float) -> float:
    """The stored line: a confidence for levels; for percentages, how far from 0 or 1."""
    return confidence_line if kind == "level" else round((1 - confidence_line) / 2, 3)


def proposals(db: Session) -> list[dict]:
    rows = db.scalars(select(Feedback).where(Feedback.kind == "correction")).all()
    grouped: dict[tuple[str, str], list[tuple[float, bool]]] = defaultdict(list)
    for row in rows:
        value = json.loads(row.value)
        if value.get("confidence") is None or value.get("judged") is None:
            continue
        grouped[(row.model, value["kind"])].append(
            (float(value["confidence"]), _right(value["kind"], value["judged"], value["corrected"]))
        )
    declined = settings_store.get(db, DECLINED_KEY) or {}
    names = load().models
    found = []
    for (model, kind), items in grouped.items():
        if len(items) < MIN_CORRECTIONS:
            continue
        chosen = None
        for step in STEPS:
            sure = [right for confidence, right in items if confidence >= step]
            if len(sure) >= 3 and sum(sure) / len(sure) >= RIGHT_SHARE:
                chosen = step
                break
        if chosen is None:
            chosen = STEPS[-1]
        proposed = _line_value(kind, chosen)
        current = line_for(db, model)[kind]
        if abs(proposed - current) < 0.05 or declined.get(f"{model}|{kind}") == proposed:
            continue
        right = sum(r for _c, r in items)
        found.append({
            "model": model, "model_name": names[model].name if model in names else model,
            "kind": kind, "current": current, "proposed": proposed,
            "corrections": len(items), "right": right,
        })  # fmt: skip
    return found


def accept(db: Session, model: str, kind: str, value: float) -> dict:
    if kind not in DEFAULT_LINE:
        raise RudconError("Unknown kind of answer.", code="invalid_input", status=422)
    stored = settings_store.get(db, line_key(model))
    stored = stored if isinstance(stored, dict) else {}
    stored[kind] = value
    settings_store.put(db, line_key(model), stored)
    return line_for(db, model)


def decline(db: Session, model: str, kind: str, value: float) -> None:
    declined = settings_store.get(db, DECLINED_KEY) or {}
    declined[f"{model}|{kind}"] = value
    settings_store.put(db, DECLINED_KEY, declined)
