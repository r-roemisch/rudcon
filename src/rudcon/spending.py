"""Spending: what the Models have cost this month, and the cap that stops them.

Every Model call is written to the ledger with its cost (`record_call`). Before a call,
`ensure_within_cap` refuses it once the month's spending has reached the cap
(docs/SPEC.md, rules 8 and section 9, rule 7). The cap is the value set on the Models page,
or else RUDCON_SPENDING_CAP_USD.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from rudcon import prompt_versions, request_id, settings_store
from rudcon.config import get_settings
from rudcon.errors import RudconError
from rudcon.tables import ModelCall, utcnow

CAP_KEY = "spending_cap_usd"


class SpendingCapReached(RudconError):
    status = 402
    code = "cap_reached"
    action = ("Open Models", "/models")


@dataclass(frozen=True, slots=True)
class MonthSpend:
    total_usd: float
    cap_usd: float
    calls: int
    # Successful calls whose cost is unknown. When this is not 0, the total is a lower bound.
    calls_without_cost: int

    @property
    def reached(self) -> bool:
        return self.total_usd >= self.cap_usd


def month_start(now: datetime | None = None) -> datetime:
    now = now or utcnow()
    return datetime(now.year, now.month, 1)


def cap_usd(db: Session) -> float:
    stored = settings_store.get(db, CAP_KEY)
    return float(stored) if stored is not None else get_settings().spending_cap_usd


def month_spend(db: Session, now: datetime | None = None) -> MonthSpend:
    since = month_start(now)
    total, calls = db.execute(
        select(func.coalesce(func.sum(ModelCall.cost_usd), 0.0), func.count()).where(
            ModelCall.at >= since
        )
    ).one()
    unknown = db.scalar(
        select(func.count()).where(
            ModelCall.at >= since, ModelCall.cost_usd.is_(None), ModelCall.ok.is_(True)
        )
    )
    return MonthSpend(
        total_usd=round(float(total), 6),
        cap_usd=cap_usd(db),
        calls=int(calls),
        calls_without_cost=int(unknown or 0),
    )


def ensure_within_cap(db: Session, now: datetime | None = None) -> None:
    """Raise SpendingCapReached when this month's spending has reached the cap."""
    spend = month_spend(db, now)
    if spend.reached:
        raise SpendingCapReached(
            f"This month's spending of ${spend.total_usd:.2f} has reached the cap of "
            f"${spend.cap_usd:.2f}, so Rudcon calls no Model until the cap is raised or "
            "the month ends. You can raise it on the Models page."
        )


def likely_cost(
    chars_in: int, tokens_out: int, price_in: float | None, price_out: float | None
) -> float:
    """What a call probably costs at most, from its length (about four characters a token)
    and its answer's length limit: for calls that got no answer but may be charged."""
    return ((chars_in / 4) * (price_in or 0.0) + tokens_out * (price_out or 0.0)) / 1_000_000


def record_call(
    db: Session,
    *,
    task: str,
    model: str,
    provider: str,
    input_tokens: int = 0,
    output_tokens: int = 0,
    reasoning_tokens: int = 0,
    cost_usd: float | None = None,
    price_in_per_mtok: float | None = None,
    price_out_per_mtok: float | None = None,
    ok: bool = True,
    error: str = "",
    purpose: str = "",
    at: datetime | None = None,
) -> ModelCall:
    """Write one call to the ledger. When the provider reported no cost, it is worked out
    from the catalogue's prices, so that every call counts toward the cap."""
    if cost_usd is None and price_in_per_mtok is not None:
        cost_usd = (
            input_tokens * price_in_per_mtok + output_tokens * (price_out_per_mtok or 0.0)
        ) / 1_000_000
    call = ModelCall(
        at=at or utcnow(),
        task=task[:40],
        purpose=purpose[:80],
        model=model[:120],
        provider=provider[:40],
        input_tokens=max(0, int(input_tokens)),
        output_tokens=max(0, int(output_tokens)),
        reasoning_tokens=max(0, int(reasoning_tokens)),
        cost_usd=cost_usd,
        ok=ok,
        error=error[:300],
        request_id=request_id.current()[:64],
        prompts=prompt_versions.of(task),
    )
    db.add(call)
    db.flush()
    return call
