"""The Models page: which Model does each task, what the month has cost, the cap, the
Model check, and moving every Model at once to the cheapest or back to the defaults."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from rudcon import settings_store, spending
from rudcon.config import get_settings
from rudcon.db import Database, ledger_scope
from rudcon.knowledge import index
from rudcon.llm import all_models, check, tasks
from rudcon.llm.catalogue import load
from rudcon.llm.openrouter import NoKey
from rudcon.tables import ModelCall

router = APIRouter(prefix="/api")


class TaskChange(BaseModel):
    model: str | None = Field(None, max_length=200)
    temperature: float | None = None
    clear_temperature: bool = False
    max_tokens: int | None = None


class CapChange(BaseModel):
    cap_usd: float = Field(ge=0, le=10_000)


class CheckRequest(BaseModel):
    models: list[str] | None = None


def _usage(_db: Session, by=ModelCall.task) -> dict[str, dict]:
    """This month's calls per task, or per Model, from the ledger in the Author's own
    database."""
    with ledger_scope() as db:
        return _usage_in(db, by)


def _usage_in(db: Session, by=ModelCall.task) -> dict[str, dict]:
    rows = db.execute(
        select(
            by,
            func.count(),
            func.coalesce(func.sum(ModelCall.input_tokens), 0),
            func.coalesce(func.sum(ModelCall.output_tokens), 0),
            func.coalesce(func.sum(ModelCall.reasoning_tokens), 0),
            func.coalesce(func.sum(ModelCall.cost_usd), 0.0),
        )
        .where(ModelCall.at >= spending.month_start())
        .group_by(by)
    ).all()
    return {
        key: {
            "calls": int(calls),
            "input_tokens": int(tokens_in),
            "output_tokens": int(tokens_out),
            # Part of the output tokens: what the Models spent thinking.
            "reasoning_tokens": int(thinking),
            "cost_usd": round(float(cost), 6),
        }
        for key, calls, tokens_in, tokens_out, thinking, cost in rows
    }


_NO_USE = {"calls": 0, "input_tokens": 0, "output_tokens": 0, "reasoning_tokens": 0,
           "cost_usd": 0.0}  # fmt: skip


def _spending(_db: Session) -> dict:
    with ledger_scope() as db:
        return _spending_in(db)


def _spending_in(db: Session) -> dict:
    spend = spending.month_spend(db)
    return {
        "month": spending.month_start().strftime("%B %Y"),
        "total_usd": spend.total_usd,
        "cap_usd": spend.cap_usd,
        "calls": spend.calls,
        "calls_without_cost": spend.calls_without_cost,
        "reached": spend.reached,
    }


@router.get("/models")
def models_page(db: Database) -> dict:
    catalogue = load()
    usage = _usage(db)
    by_model = _usage(db, ModelCall.model)
    checks = check.last_results()
    task_rows = []
    for task in tasks.TASKS:
        current = tasks.setting(db, task.key)
        task_rows.append(
            {
                "key": task.key,
                "name": task.name,
                "kind": task.kind,
                "what": task.what,
                "model": current.model.id,
                "default_model": catalogue.defaults[task.key],
                "temperature": current.temperature,
                "max_tokens": current.max_tokens,
                "usage": usage.get(task.key, _NO_USE),
            }
        )
    task_keys = {task.key for task in tasks.TASKS}
    return {
        "key_set": bool(get_settings().openrouter_key),
        "spending": _spending(db),
        "tasks": task_rows,
        # What each of the two buttons would change, for the Author to confirm.
        "all_models": {
            to: [_change(change) for change in all_models.changes(db, to)]
            for to in ("cheapest", "defaults")
        },
        "other_usage": [
            {"task": key, **value} for key, value in sorted(usage.items()) if key not in task_keys
        ],
        "catalogue": [
            {
                "id": spec.id,
                "name": spec.name,
                "maker": spec.maker,
                "kind": spec.kind,
                "tier": spec.tier,
                "price_in": spec.price_in,
                "price_out": spec.price_out,
                "temperature": spec.temperature,
                "note": spec.note,
                "check": checks.get(spec.id),
                "usage": by_model.get(spec.id, _NO_USE),
            }
            for spec in catalogue.models.values()
        ],
    }


@router.patch("/models/tasks/{key}")
def change_task(key: str, body: TaskChange, db: Database) -> dict:
    before = tasks.setting(db, key)
    after = tasks.change(
        db,
        key,
        model=body.model,
        temperature=body.temperature,
        max_tokens=body.max_tokens,
        clear_temperature=body.clear_temperature,
    )
    if key == "embedding" and after.model.id != before.model.id:
        # Vectors of two Models cannot be compared: every document waits to be made
        # searchable by meaning with the new Model, from the Knowledge base page.
        index.reset_vectors(db)
    return {
        "model": after.model.id,
        "temperature": after.temperature,
        "max_tokens": after.max_tokens,
    }


def _change(change: all_models.Change) -> dict:
    return {"what": change.what, "before": change.before, "after": change.after}


@router.post("/models/all/{to}")
def change_all_models(to: all_models.Target, db: Database) -> dict:
    return {"changed": [_change(change) for change in all_models.apply(db, to)]}


@router.put("/spending/cap")
def change_cap(body: CapChange, db: Database) -> dict:
    with ledger_scope() as ledger:
        settings_store.put(ledger, spending.CAP_KEY, round(body.cap_usd, 2))
    return _spending(db)


@router.post("/models/check")
async def check_models(body: CheckRequest) -> list[dict]:
    if not get_settings().openrouter_key:
        raise NoKey("The Model check")
    return await check.check(body.models)
