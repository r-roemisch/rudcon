"""What each case cost, and what Rudcon's agents did while it ran.

A case runs inside `measuring(log)`. Every call Rudcon writes to its spending ledger is added
to that case's log (Rudcon's side), and every answer the grader receives is added by the
grader (the grader's side). The chat's and the Suggestion run's steps are watched the same
way: each decision the Model makes (a Tool to use, or an answer), and the passages its Tools
returned. Cases may run side by side; each sees only its own log.
"""

from __future__ import annotations

import contextvars
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field

_current: contextvars.ContextVar[CaseLog | None] = contextvars.ContextVar("case", default=None)
_installed = False
# Called with every cost seen, case or not: the budget guard's own count.
_on_cost: list[Callable[[float], None]] = []


@dataclass
class CaseLog:
    rudcon_usd: float = 0.0
    grader_usd: float = 0.0
    calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    grader_calls: int = 0
    # The chat's or a Suggestion run's decisions, in order: {"use": ..., "input": ...} or
    # {"answer": ...} (or {"suggestions": [...]}, as the Model wrote them).
    actions: list[dict] = field(default_factory=list)
    # Every passage the Tools returned in the turn, and the Tools' outcomes.
    passages: list[dict] = field(default_factory=list)
    outcomes: list[dict] = field(default_factory=list)

    def as_cost(self) -> dict:
        return {
            "rudcon_usd": round(self.rudcon_usd, 6),
            "grader_usd": round(self.grader_usd, 6),
            "total_usd": round(self.rudcon_usd + self.grader_usd, 6),
            "calls": self.calls,
            "tokens_in": self.tokens_in,
            "tokens_out": self.tokens_out,
            "grader_calls": self.grader_calls,
        }


def current() -> CaseLog | None:
    return _current.get()


@contextmanager
def measuring(log: CaseLog) -> Iterator[CaseLog]:
    token = _current.set(log)
    try:
        yield log
    finally:
        _current.reset(token)


def on_cost(callback: Callable[[float], None]) -> None:
    _on_cost.append(callback)


def clear_callbacks() -> None:
    _on_cost.clear()


def grader_cost(cost: float, tokens_in: int = 0, tokens_out: int = 0) -> None:
    """The grader saw an answer that cost this much."""
    log = _current.get()
    if log is not None:
        log.grader_usd += cost
        log.grader_calls += 1
    for callback in _on_cost:
        callback(cost)


def install() -> None:
    """Watch Rudcon's ledger and agents. Safe to call twice."""
    global _installed
    if _installed:
        return
    from rudcon import spending
    from rudcon.chat import agent as chat_agent
    from rudcon.suggest import agent as suggest_agent

    real_record = spending.record_call

    def record_call(db, **kwargs):
        row = real_record(db, **kwargs)
        cost = float(row.cost_usd or 0.0)
        log = _current.get()
        if log is not None:
            log.rudcon_usd += cost
            log.calls += 1
            log.tokens_in += int(kwargs.get("input_tokens") or 0)
            log.tokens_out += int(kwargs.get("output_tokens") or 0)
        for callback in _on_cost:
            callback(cost)
        return row

    spending.record_call = record_call

    for module in (chat_agent, suggest_agent):
        _watch(module)
    _installed = True


def _watch(module) -> None:
    """Wrap an agent's `decide` and `finish` nodes. The graph is built anew for every run
    from the module's names, so the wrapped ones are used from then on."""
    real_decide, real_finish = module.decide, module.finish

    async def decide(state):
        result = await real_decide(state)
        log = _current.get()
        if log is not None:
            log.actions.append(dict(result.get("action") or {}))
        return result

    def finish(state):
        log = _current.get()
        if log is not None:
            log.outcomes = [dict(o) for o in state.get("outcomes", [])]
            log.passages = [p for o in state.get("outcomes", []) for p in o.get("passages", [])]
        return real_finish(state)

    module.decide, module.finish = decide, finish
