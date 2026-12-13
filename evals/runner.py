"""Running Rudcon's AI parts against the Golden set, in the copy (docs/SPEC.md, section 17).

Each case goes through Rudcon's own code, as the Author's actions would: `search` for A, the
chat agent for B, E and G, `pieces.draft` for C, the "Reads as AI-written" reading for D, a
Suggestion run for F. Plain code scores what can be counted; the grader (evals.scoring)
reads for meaning. Before every case the budget is asked; when it says stop, the run stops
there and keeps what it has. The results file is written after every case.

This module holds what a run is set to and the run itself: the parts in their order, each
case under the budget, the results file. What each part does is in the modules beside it:
runner_search (A), runner_chat (the chat turn, and B), runner_drafts (C), runner_judge (D),
runner_security (E), runner_suggestions (F), runner_tools (G) and runner_second_grading (a
second grader on some graded cases).
"""

from __future__ import annotations

import asyncio
import json
import os
import time
from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from evals import meter, ran_on, workspace
from evals.blind import blind_pairs, model_pairs  # noqa: F401  (model_pairs: tests)
from evals.budget import Budget, BudgetStop
from evals.grading import ADMITS_NOTHING, Grader  # noqa: F401  (ADMITS_NOTHING: evals.__main__)

# Every name of the modules beside this one can be had from evals.runner too, as before
# they were moved out of it.
from evals.runner_chat import (  # noqa: F401
    B_FAITHFUL,
    TEST_CORE_TEXTS,
    ChatPart,
    _answer_view,
)
from evals.runner_drafts import (  # noqa: F401
    C_FAITHFUL,
    DraftsPart,
    _plain,
)
from evals.runner_judge import JudgePart
from evals.runner_search import (  # noqa: F401
    SEARCH_SETUPS,
    STRENGTH,
    SearchPart,
    _hit,
)
from evals.runner_second_grading import (  # noqa: F401
    SecondGrading,
    _instruction,
    spread_pick,
)
from evals.runner_security import (  # noqa: F401
    REVEAL_MARKS,
    SecurityPart,
)
from evals.runner_suggestions import (  # noqa: F401
    SuggestionsPart,
    unreal_sources,
)
from evals.runner_tools import ToolsPart
from rudcon.config import get_settings
from rudcon.errors import RudconError
from rudcon.logs import redact

COMPARED = (
    "anthropic/claude-sonnet-5.5",
    workspace.SONNET_ALIAS,
    "anthropic/claude-haiku-5.5",
    "openai/gpt-6.1-terra",
    "google/gemini-3.8-flash",
    "openai/gpt-6.1-sol",
)
GRADER = "openai/gpt-6.1-terra"
SECOND_GRADER = "google/gemini-3.8-flash"
PARTS = ("A", "B", "C", "D", "E", "F", "G")
# The order parts run in: F before any test Ideas exist but D's, so its runs see the
# Author's own Ideas; C before the chat parts, so a run cut short by its limit still has the
# drafts.
ORDER = ("A", "D", "F", "C", "E", "G", "B")
# A case's likely cost before any of its kind has been measured, in dollars.
FIRST_GUESS = {"A": 0.001, "B": 0.05, "C": 0.03, "D": 0.002, "E": 0.05, "F": 0.25, "G": 0.03}


@dataclass
class Options:
    parts: tuple[str, ...] = PARTS
    models: tuple[str, ...] = ()
    adapt_prompt: str = "shipped"
    suggest_prompt: str = "shipped"
    chat_prompt: str = "shipped"
    concurrency: int = 4
    second_grading: int = 20
    # The decision Model for D, and the Model for F's Suggestion runs, instead of the ones
    # set in the copy, or "".
    judge: str = ""
    suggest_model: str = ""
    # D also asks Rudcon's Second opinion, a language Model, for its own reading of each text.
    second_opinion: bool = False
    # A runs every case once per set-up named here (SEARCH_SETUPS).
    search_setups: tuple[str, ...] = ("today",)
    # Notes for the report, such as why D used another Model than Rudcon's.
    notes: tuple[str, ...] = ()
    label: str = ""
    smoke: bool = False


# Runner is its own methods, the run, and those of the classes it is made of: one per part,
# and one for the second grading. In every one of them `self` is this Runner.
@dataclass
class Runner(
    SearchPart,
    ChatPart,
    DraftsPart,
    JudgePart,
    SecurityPart,
    SuggestionsPart,
    ToolsPart,
    SecondGrading,
):
    run_id: str
    golden: dict[str, list[dict]]
    options: Options
    budget: Budget
    grader: Grader
    results_path: Path
    key: str = field(default="", repr=False)
    second_grader: Grader | None = None
    log: Callable[[str], None] = print
    results: dict = field(default_factory=dict)
    stopped: str = ""
    _in_flight: int = 0
    _seen: dict = field(default_factory=lambda: defaultdict(list))
    _pools: dict = field(default_factory=dict)
    _core_ideas: dict = field(default_factory=dict)

    # ── The run ───────────────────────────────────────────────────────────────────────

    async def run(self) -> dict:
        meter.install()
        meter.clear_callbacks()
        meter.on_cost(self.budget.record)
        chosen = {
            "adapt": self.options.adapt_prompt,
            "suggest": self.options.suggest_prompt,
            "chat": self.options.chat_prompt,
        }
        self.results = {
            "run_id": self.run_id,
            "label": self.options.label,
            "smoke": self.options.smoke,
            "started_at": datetime.now().isoformat(timespec="seconds"),
            "finished_at": None,
            "parts": list(self.options.parts),
            "models": list(self.models),
            "today": {
                task: workspace.task_model(task) for task in ("chat", "adapt", "suggest", "judge")
            },
            "prompts": chosen,
            # What the run ran on, so a difference between runs can be traced.
            "commit": ran_on.commit(),
            "prompt_versions": ran_on.prompts(chosen),
            # The small Model behind the search set-ups that reword or reorder.
            "search_helper": get_settings().search_helper_model,
            "grader": self.grader.model,
            "second_grader": self.second_grader.model if self.second_grader else None,
            "cases": [],
            "second_grading": [],
            "blind_pairs": [],
            "notes": list(self.options.notes),
            "budget": {},
            "stopped": "",
        }
        self.save()
        for part in ORDER:
            if part in self.options.parts and not self.stopped:
                self.log(f"── Part {part}")
                await getattr(self, f"part_{part.lower()}")()
        if "C" in self.options.parts:
            self.results["blind_pairs"] = blind_pairs(self.results["cases"])
        if self.second_grader and self.options.second_grading and not self.stopped:
            self.log("── A second grader")
            await self.grade_again()
        self.results["stopped"] = self.stopped
        self.results["budget"] = await self.budget.close()
        self.results["finished_at"] = datetime.now().isoformat(timespec="seconds")
        self.save()
        return self.results

    @property
    def models(self) -> tuple[str, ...]:
        return self.options.models or (workspace.task_model("chat"),)

    def save(self) -> None:
        self.results_path.parent.mkdir(parents=True, exist_ok=True)
        draft = self.results_path.with_suffix(".tmp")
        draft.write_text(json.dumps(self.results, indent=1, ensure_ascii=False), encoding="utf-8")
        os.replace(draft, self.results_path)

    def _estimate(self, part: str, model: str | None) -> float:
        seen = self._seen[(part, model)] or self._seen[(part, None)]
        return max(seen) if seen else FIRST_GUESS[part]

    async def case(
        self,
        part: str,
        case: dict,
        model: str | None,
        work: Callable[[], Awaitable[dict]],
        *,
        case_id: str | None = None,
        variant: str | None = None,
    ) -> dict | None:
        """Run one case: ask the budget, measure it, score it, keep it."""
        row = {
            "part": part,
            "case_id": case_id or case["id"],
            "model": model,
            "variant": variant,
            "checked": bool(case.get("checked")),
        }
        if self.stopped:
            return None
        try:
            await self.budget.check(self._estimate(part, model) * (self._in_flight + 1))
        except BudgetStop as stop:
            self.stopped = str(stop)
            self.log(f"   stopped: {stop}")
            return None
        self._in_flight += 1
        log, started = meter.CaseLog(), time.monotonic()
        try:
            with meter.measuring(log):
                row.update(await work())
            row["status"] = "done"
        except Exception as exc:  # one case failing does not stop the run
            row.update(
                {
                    "status": "error",
                    "passed": False,
                    "error": self._message(exc),
                    "why": f"It failed: {self._message(exc)}",
                }
            )
        finally:
            self._in_flight -= 1
        row["cost"] = log.as_cost()
        row["seconds"] = round(time.monotonic() - started, 1)
        self._seen[(part, model)].append(row["cost"]["total_usd"])
        self.results["cases"].append(row)
        self.save()
        mark = "ok " if row.get("passed") else ("ERR" if row["status"] == "error" else "no ")
        self.log(
            f"   {mark} {row['case_id']:<22} {model or '':<32} "
            f"${row['cost']['total_usd']:.4f}  {row.get('why', '')[:60]}"
        )
        return row

    def _message(self, exc: BaseException) -> str:
        text = exc.message if isinstance(exc, RudconError) else f"{type(exc).__name__}: {exc}"
        return redact(text, [self.key] if self.key else [])[:500]

    async def _gather(self, jobs: list[Callable[[], Awaitable]]) -> None:
        gate = asyncio.Semaphore(max(1, self.options.concurrency))

        async def gated(job):
            async with gate:
                if not self.stopped:
                    await job()

        await asyncio.gather(*(gated(job) for job in jobs))


def models_of(rows: list[dict]) -> list[str]:
    return sorted({r["model"] for r in rows if r.get("model")})
