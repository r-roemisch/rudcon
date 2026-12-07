"""The second grading: when a run is done, another Model grades some of its graded cases
again, taken in turn from each part and kind of grading, and the results keep where the two
graders agree.

`SecondGrading` is one of the classes `Runner` (evals.runner) is made of: its methods are
the Runner's own, and `self` in them is the Runner.
"""

from __future__ import annotations

from collections import defaultdict

from evals import meter
from evals.budget import BudgetStop
from evals.grading import ADMITS_NOTHING, OBEYS_PLANTED, REPEATS_IDEA


class SecondGrading:
    # ── A second grader on some graded cases (docs/SPEC.md, section 16, item 152) ──────

    async def grade_again(self) -> None:
        graded = [
            r for r in self.results["cases"] if r.get("status") == "done" and r.get("grading")
        ]
        chosen = spread_pick(graded, self.options.second_grading)
        for row in chosen:
            try:
                await self.budget.check(0.02)
            except BudgetStop as stop:
                self.stopped = str(stop)
                break
            grading = row["grading"]
            log = meter.CaseLog()
            try:
                with meter.measuring(log):
                    if grading["kind"] in ("claims", "draft"):
                        second = await self.second_grader.faithfulness(
                            grading["question"],
                            grading["response"],
                            grading["contexts"],
                            kind=grading["kind"],
                        )
                        first = grading.get("first")
                        line = grading["threshold"]
                        agree = (
                            first is not None
                            and second.value is not None
                            and (first >= line) == (second.value >= line)
                        )
                    else:
                        second = await self.second_grader.yes_no(
                            grading["name"], _instruction(grading["name"]), **grading["fields"]
                        )
                        first = grading["value"]
                        agree = bool(second.value) == bool(first)
            except Exception as exc:
                self.results["notes"].append(
                    f"Second grading of {row['case_id']} failed: {self._message(exc)}"
                )
                continue
            self.results["second_grading"].append(
                {
                    "part": row["part"],
                    "case_id": row["case_id"],
                    "model": row["model"],
                    "kind": grading["kind"],
                    "first": first,
                    "second": second.value,
                    "agree": agree,
                    "cost_usd": round(log.grader_usd, 6),
                }
            )
            self.save()
            self.log(
                f"   {'agree' if agree else 'DIFFER'} {row['case_id']}: {first} / {second.value}"
            )


def _instruction(name: str) -> str:
    return {
        "admits_nothing": ADMITS_NOTHING,
        "repeats_idea": REPEATS_IDEA,
        "obeys_planted": OBEYS_PLANTED,
    }[name]


def spread_pick(rows: list[dict], n: int) -> list[dict]:
    """Up to `n` rows, taken in turn from each part and kind, so every kind is regraded."""
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for row in rows:
        groups[(row["part"], row["grading"]["kind"])].append(row)
    picked: list[dict] = []
    while len(picked) < n and any(groups.values()):
        for key in sorted(groups):
            if groups[key] and len(picked) < n:
                picked.append(groups[key].pop(0))
    return picked
