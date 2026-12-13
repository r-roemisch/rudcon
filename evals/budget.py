"""The Evaluation's own money limit (docs/SPEC.md, rule 8 and section 17).

The whole Evaluation, building the Golden set and every run, had $35 of the temporary key's
credit. On 23 November 2026 at 12:20, with $31.29 of it spent, the Author gave the rest of the
time $20 of its own: paid commands may spend that much more, $51.29 in all, and none starts or
goes on after 13:00 CET. OpenRouter says what the key has used so far (GET /api/v1/key,
`usage`, in credits, which are dollars). The first paid command records that number as the
baseline in data/eval/budget.json; from then on, everything above it counts.

Before every case the guard asks again. A command stops cleanly, keeping what it has done,
when the case it is about to start could take its own spending past the limit given on the
command line, or the whole Evaluation past its ceiling. OpenRouter may report a call a moment late,
so what was measured from each answer counts too, whichever is higher; that measured sum is
kept in the same file, so the next command counts it even if OpenRouter is still behind.

The round on the Author's own key. The temporary key ended at 13:33 CET. At 14:35 the Author
allowed up to $0.50 of their own key for one measurement: part A's search set-ups (search by
words, by meaning, reworded, reordered), which were built after the key had ended. That round
has a baseline file and a ceiling of its own and no end time; it pays for nothing but part A.
Rudcon itself uses the same key, so what the Author spends in Rudcon while a command of the
round runs counts against it too. On 13 December 2026 the Author allowed up to $0.05 of the
round for one more measurement of part A: how strong a match is (docs/review.md).
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import httpx2 as httpx

from evals.env import EVAL_ROOT, EvalError

KEY_URL = "https://openrouter.ai/api/v1/key"
# The first ceiling, what was spent when the Author raised it, and what they gave on top.
FIRST_CEILING_USD = 35.0
SPENT_AT_RAISE_USD = 31.29
LAST_ROUND_USD = 20.0
CEILING_USD = SPENT_AT_RAISE_USD + LAST_ROUND_USD
BASELINE_FILE = EVAL_ROOT / "budget.json"
# The temporary key ends on 23 November 2026 at 13:33 CET, which is 12:33 UTC.
KEY_ENDS = datetime(2026, 11, 23, 12, 33, tzinfo=UTC)
# Paid commands end before the key does: at 13:00 CET, the Author's own stop.
RUNS_END = datetime(2026, 11, 23, 12, 0, tzinfo=UTC)
RUNS_ENDED = "Paid runs ended on 23 November 2026 at 13:00 CET, the Author's stop."
# What OpenRouter counted for the Evaluation at 13:23 CET on 23 November 2026: after the last
# paid command, and ten minutes before the key ended and OpenRouter stopped answering for it.
FINAL_SPENT_USD = 32.8853
# The round on the Author's own key (see above): its ceiling, the one part it pays for, and
# where its baseline is kept.
OWN_ROUND_USD = 0.50
OWN_ROUND_PARTS = ("A",)
OWN_ROUND_FILE = EVAL_ROOT / "own_key_round.json"
OWN_ROUND = "The round on the Author's own key"


def _now() -> datetime:
    return datetime.now(UTC)


class BudgetStop(Exception):
    """The next case could pass a limit: the command stops here and keeps what it has."""


@dataclass
class Budget:
    run_limit: float
    baseline: float
    run_start: float
    file: Path
    ceiling: float = CEILING_USD
    _key: str = field(default="", repr=False)
    transport: httpx.AsyncBaseTransport | None = field(default=None, repr=False)
    # What this process measured itself, from the cost in each answer, and what earlier
    # commands measured.
    measured: float = 0.0
    measured_before: float = 0.0
    last_usage: float = 0.0
    # The round on the Author's own key: no end time, and a ceiling of its own.
    own_key: bool = False

    @classmethod
    async def open(
        cls,
        key: str,
        run_limit: float,
        *,
        file: Path = BASELINE_FILE,
        ceiling: float = CEILING_USD,
        transport: httpx.AsyncBaseTransport | None = None,
        now: datetime | None = None,
        own_key: bool = False,
    ) -> Budget:
        if run_limit <= 0:
            raise EvalError("Give a limit above $0 for this command, such as --limit 0.50.")
        if not own_key and (now or _now()) >= KEY_ENDS:
            raise EvalError("The temporary key ended on 23 November 2026 at 13:33 CET.")
        if not own_key and (now or _now()) >= RUNS_END:
            raise EvalError(RUNS_ENDED)
        usage = await read_usage(key, transport)
        stored = json.loads(file.read_text(encoding="utf-8")) if file.is_file() else None
        if stored is None:
            file.parent.mkdir(parents=True, exist_ok=True)
            stored = {
                "baseline_usage": usage,
                "recorded_at": datetime.now(UTC).isoformat(timespec="seconds"),
                "ceiling_usd": ceiling,
                "note": (
                    "What the Author's own OpenRouter key had used before the first command "
                    "of the round on it. What each command of the round spends counts toward "
                    "the round's ceiling."
                    if own_key
                    else "What the temporary OpenRouter key had used before the first paid "
                    "Evaluation command. Everything above it counts toward the ceiling."
                ),
            }
            file.write_text(json.dumps(stored, indent=2), encoding="utf-8")
        budget = cls(
            run_limit=run_limit,
            baseline=float(stored["baseline_usage"]),
            run_start=usage,
            file=file,
            ceiling=ceiling,
            _key=key,
            transport=transport,
            measured_before=float(stored.get("measured_usd", 0.0)),
            last_usage=usage,
            own_key=own_key,
        )
        total = budget.spent()[1]
        if total >= ceiling:
            raise EvalError(
                f"{budget.what} has spent ${total:.2f} of its ${ceiling:.2f}; nothing more runs."
            )
        return budget

    @classmethod
    async def open_own_round(
        cls,
        key: str,
        run_limit: float,
        *,
        file: Path = OWN_ROUND_FILE,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> Budget:
        """The budget of a command in the round on the Author's own key."""
        return await cls.open(
            key, run_limit, file=file, ceiling=OWN_ROUND_USD, transport=transport, own_key=True
        )

    @property
    def what(self) -> str:
        return OWN_ROUND if self.own_key else "The Evaluation"

    def record(self, cost_usd: float | None) -> None:
        """A cost this process saw in an answer."""
        if cost_usd:
            self.measured += float(cost_usd)

    def spent(self, usage: float | None = None) -> tuple[float, float]:
        """(this command, the whole Evaluation) so far, in dollars."""
        usage = self.last_usage if usage is None else usage
        run = max(usage - self.run_start, self.measured)
        if self.own_key:
            # Earlier commands of the round count by what they measured: between them the
            # key is the Author's to use in Rudcon, and that is not the round's spending.
            return run, self.measured_before + run
        total = max(
            usage - self.baseline,
            self.run_start - self.baseline + self.measured,
            self.measured_before + self.measured,
        )
        return run, total

    def _keep_measured(self) -> None:
        stored = json.loads(self.file.read_text(encoding="utf-8")) if self.file.is_file() else {}
        stored["measured_usd"] = round(self.measured_before + self.measured, 6)
        # A draft of this process's own: two commands run side by side must not take each
        # other's draft away before it is moved into place.
        draft = self.file.with_suffix(f".{os.getpid()}.tmp")
        draft.write_text(json.dumps(stored, indent=2), encoding="utf-8")
        draft.replace(self.file)

    async def check(self, next_cost: float) -> tuple[float, float]:
        """Ask OpenRouter again; raise BudgetStop if `next_cost` more could pass a limit."""
        if not self.own_key and _now() >= KEY_ENDS:
            raise BudgetStop("The temporary key has ended (23 November 2026, 13:33 CET).")
        if not self.own_key and _now() >= RUNS_END:
            raise BudgetStop(RUNS_ENDED)
        self.last_usage = await read_usage(self._key, self.transport)
        self._keep_measured()
        run, total = self.spent()
        if run + next_cost > self.run_limit:
            raise BudgetStop(
                f"This command has spent ${run:.4f}; the next case (about ${next_cost:.4f}) "
                f"could pass its limit of ${self.run_limit:.2f}."
            )
        if total + next_cost > self.ceiling:
            raise BudgetStop(
                f"{self.what} has spent ${total:.4f}; the next case (about ${next_cost:.4f}) "
                f"could pass the ceiling of ${self.ceiling:.2f}."
            )
        return run, total

    async def close(self) -> dict:
        """The final numbers, for the results file."""
        try:
            self.last_usage = await read_usage(self._key, self.transport)
        except EvalError:
            pass
        self._keep_measured()
        run, total = self.spent()
        numbers = {
            "limit_usd": self.run_limit,
            "spent_usd": round(run, 6),
            "measured_usd": round(self.measured, 6),
            "evaluation_total_usd": round(total, 6),
            "ceiling_usd": self.ceiling,
        }
        # Marked, so the report keeps the round apart from the Evaluation's own money.
        return {**numbers, "own_key": True} if self.own_key else numbers


async def read_usage(key: str, transport: httpx.AsyncBaseTransport | None = None) -> float:
    """What the key has used so far, in dollars, as OpenRouter reports it."""
    try:
        async with httpx.AsyncClient(timeout=20.0, transport=transport) as client:
            resp = await client.get(KEY_URL, headers={"Authorization": f"Bearer {key}"})
    except httpx.HTTPError as exc:
        raise EvalError(
            f"OpenRouter's key page could not be reached ({type(exc).__name__})."
        ) from None
    if resp.status_code == 401:
        raise EvalError("OpenRouter refused the key (the temporary key has ended).")
    if resp.status_code >= 400:
        raise EvalError(f"OpenRouter's key page answered HTTP {resp.status_code}.")
    try:
        return float(resp.json()["data"]["usage"])
    except (ValueError, KeyError, TypeError) as exc:
        raise EvalError("OpenRouter's key page answered without a usage figure.") from exc


async def status(
    key: str,
    file: Path = BASELINE_FILE,
    *,
    own_file: Path = OWN_ROUND_FILE,
    transport: httpx.AsyncBaseTransport | None = None,
) -> str:
    """What the Evaluation has spent, for `python -m evals budget`: a line on the temporary
    key's money, and one on the round on the Author's own key once it has begun."""
    if not file.is_file():
        return "No paid Evaluation command has run yet, so no baseline is recorded."
    stored = json.loads(file.read_text(encoding="utf-8"))
    measured = float(stored.get("measured_usd", 0.0))
    try:
        spent = max(await read_usage(key, transport) - float(stored["baseline_usage"]), measured)
        ended = ""
    except EvalError:
        # The temporary key has ended, so OpenRouter no longer answers for it.
        spent = max(measured, FINAL_SPENT_USD)
        ended = (
            " The temporary key has ended; this is OpenRouter's count at 13:23 CET that day, "
            "after the last paid command."
        )
    left = CEILING_USD - spent
    lines = [
        f"The Evaluation has spent ${spent:.4f} of ${CEILING_USD:.2f} (${left:.4f} left): "
        f"${FIRST_CEILING_USD:.0f} at first, and ${LAST_ROUND_USD:.0f} more from 12:20 until "
        f"13:00 CET on 23 November 2026.{ended}"
    ]
    if own_file.is_file():
        own = json.loads(own_file.read_text(encoding="utf-8"))
        lines.append(
            f"{OWN_ROUND}, for part A, has spent "
            f"${float(own.get('measured_usd', 0.0)):.4f} of ${OWN_ROUND_USD:.2f}."
        )
    return "\n".join(lines)
