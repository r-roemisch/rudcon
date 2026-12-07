"""Part D of the Evaluation: the "Reads as AI-written" reading. Each text of the Golden
set, written by a person or by a Model, is read by the Judge, and the case passes when the
reading is on the right side of 50%. When the run asks for it, Rudcon's Second opinion reads
each text as well.

`JudgePart` is one of the classes `Runner` (evals.runner) is made of: its methods are
the Runner's own, and `self` in them is the Runner.
"""

from __future__ import annotations

from evals import workspace
from rudcon.errors import RudconError
from rudcon.judge import service as judge


class JudgePart:
    # ── D: reads as AI-written ────────────────────────────────────────────────────────

    async def part_d(self) -> None:
        idea_id = workspace.add_idea("Evaluation: texts for Reads as AI-written", None)
        if self.options.judge:
            workspace.set_model("judge", self.options.judge)
        model = workspace.task_model("judge")
        jobs = [
            lambda c=c: self.case("D", c, model, lambda c=c: self.judge_case(c, idea_id))
            for c in self.golden["D"]
        ]
        await self._gather(jobs)

    async def judge_case(self, case: dict, idea_id: int) -> dict:
        piece_id = workspace.add_piece(idea_id, "linkedin", "linkedin_post", {"text": case["text"]})
        verdict = await judge.judge_piece(piece_id)
        result = (verdict.get("results") or [{}])[0]
        percent = result.get("percent")
        if percent is None:
            right, why = False, "The Judge gave no reading (refused)."
        elif case["origin"] == "human":
            right = percent < 50
            why = "" if right else f"Written by a person, read as {percent}% AI-written."
        else:
            right = percent > 50
            why = "" if right else f"Written by a Model, read as {percent}% AI-written."
        output = {
            "percent": percent,
            "sure": result.get("sure"),
            "judge_model": verdict.get("model"),
        }
        scores = {"right_side": right}
        if self.options.second_opinion:
            # The same text read by the Second opinion's language Model, which is not shown
            # the Judge's reading. It is for information: pass or fail stays the Judge's.
            try:
                again = await judge.second_opinion(verdict["id"], "ai_written")
                opinion = (again.get("results") or [{}])[0].get("second_opinion") or {}
            except RudconError as error:
                opinion = {"reason": f"It failed: {error.message}"}
            theirs = opinion.get("percent")
            output["second_opinion"] = {
                "percent": theirs,
                "reason": opinion.get("reason"),
                "model": opinion.get("model"),
            }
            scores["second_opinion_right_side"] = theirs is not None and (
                theirs < 50 if case["origin"] == "human" else theirs > 50
            )
        return {
            "input": {"text": case["text"], "words": case.get("words")},
            "expected": {"origin": case["origin"], "source": case.get("source", {})},
            "output": output,
            "scores": scores,
            "passed": right,
            "why": why,
        }
