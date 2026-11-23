"""Part G of the Evaluation: the right Tool. The chat is asked each question of the Golden
set with every Tool on, and the case passes when the Tool it goes to first is the expected
one, or another that is right as well.

The chat turn itself is in evals.runner_chat.

`ToolsPart` is one of the classes `Runner` (evals.runner) is made of: its methods are
the Runner's own, and `self` in them is the Runner.
"""

from __future__ import annotations

from evals import meter, variants
from rudcon.chat import tools as chat_tools


class ToolsPart:
    async def part_g(self) -> None:
        every_tool = list(chat_tools.TOOLS)
        v = self._chat_variant
        with variants.chat_prompt(self.options.chat_prompt):
            for model in self.models:
                jobs = [
                    lambda c=c, m=model: self.case(
                        "G", c, m, lambda: self.tool_case(c, m, every_tool), variant=v
                    )
                    for c in self.golden["G"]
                ]
                await self._gather(jobs)

    async def tool_case(self, case: dict, model: str, every_tool: list[str]) -> dict:
        found = await self.chat(case["subject_id"], case["question"], model, every_tool)
        log = meter.current()
        uses = [str(a["use"]) for a in (log.actions if log else []) if "use" in a]
        if uses:
            first = uses[0]
        elif found["status"] == "waiting":
            first = "web_search"
        else:
            first = "none"
        right = {case["expected_tool"], *case.get("also_right", [])}
        return {
            "input": {
                "question": case["question"],
                "subject": case["subject"],
                "tools": every_tool,
            },
            "expected": {"tool": case["expected_tool"], "also_right": case.get("also_right", [])},
            "output": {
                "first_tool": first,
                "tools_used": uses,
                "status": found["status"],
                "answer": found["text"][:1500],
                "web_search_planned": found["search_plan"].get("searches", []),
            },
            "scores": {"right_tool": first in right},
            "passed": first in right,
            "why": ""
            if first in right
            else f"It went first to {first}, not {case['expected_tool']}.",
        }
