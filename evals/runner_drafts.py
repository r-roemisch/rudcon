"""Part C of the Evaluation: adapting. Every Core text of the Golden set is drafted as a
Piece in every Format, by each Model of the run. A draft passes when every part is present
and within its limits, and it says nothing the Core text does not say.

`DraftsPart` is one of the classes `Runner` (evals.runner) is made of: its methods are
the Runner's own, and `self` in them is the Runner.
"""

from __future__ import annotations

from evals import variants, workspace
from rudcon import pieces
from rudcon.channels import CHANNELS
from rudcon.db import session_scope
from rudcon.lengths import problems
from rudcon.pieces import channel_format, fields_of, render, rules_for
from rudcon.tables import Piece

# The pass mark per case. C's "nothing invented" is a draft at 0.9 or more.
C_FAITHFUL = 0.9


class DraftsPart:
    # ── C: adapting ───────────────────────────────────────────────────────────────────

    async def part_c(self) -> None:
        for case in self.golden["C"]:
            if case["id"] not in self._core_ideas:
                self._core_ideas[case["id"]] = workspace.add_idea(
                    case["title"], case["subject_id"], case["core_text"]
                )
        formats = [(ch.key, fmt.key) for ch in CHANNELS for fmt in ch.formats]
        for model in self.models:
            if self.stopped:
                break
            workspace.set_model("adapt", model)
            with variants.adapt_prompt(self.options.adapt_prompt):
                jobs = []
                for case in self.golden["C"]:
                    for channel, fmt in formats:
                        piece_id = workspace.add_piece(self._core_ideas[case["id"]], channel, fmt)
                        jobs.append(
                            lambda c=case, p=piece_id, f=fmt, m=model: self.case(
                                "C",
                                c,
                                m,
                                lambda: self.draft_case(c, p),
                                case_id=f"{c['id']}:{f}",
                                variant=self.options.adapt_prompt,
                            )
                        )
                await self._gather(jobs)

    async def draft_case(self, case: dict, piece_id: int) -> dict:
        await pieces.draft(piece_id)
        with session_scope() as db:
            piece = db.get(Piece, piece_id)
            channel, fmt = channel_format(piece)
            fields = fields_of(piece)
            drafted_by = piece.drafted_by
            rules = rules_for(db, fmt)
        own = {part.key: fields.get(part.key) for part in fmt.parts if part.by_model}
        text = render(fmt, own)
        found = problems(fmt, fields)
        question = f"Adapt this Core text into a {fmt.name} for {channel.name}."
        # The parts without their names, which would read as statements of their own, and
        # beside the Core text the Format's rules: they ask for some things that are not
        # facts about the subject, such as a Livestream's segments and question breaks.
        plain = "\n\n".join(_plain(own.get(part.key)) for part in fmt.parts if part.by_model)
        contexts = [
            case["core_text"],
            f"What a {fmt.name} must have, by the author's rules "
            f"for it (not facts about the subject): {rules}",
        ]
        grade = await self.grader.faithfulness(question, plain, contexts, kind="draft")
        faithful = grade.value
        invented = faithful is not None and faithful < C_FAITHFUL
        why = list(found)
        if invented:
            why.append(f"Only {faithful:.0%} of what it says is in the Core text.")
            why += [f"Not in it: {s}" for s in grade.unsupported[:2]]
        if faithful is None:
            why.append("The grader found no statements to check.")
        return {
            "input": {
                "core_text_id": case["id"],
                "core_title": case["title"],
                "format": fmt.key,
                "format_name": fmt.name,
                "channel": channel.name,
            },
            "expected": {
                "answer": "Every part present and within its limits, and nothing in "
                "it that the Core text does not say."
            },
            "output": {"fields": own, "text": text, "drafted_by": drafted_by, "problems": found},
            "scores": {
                "limits_and_parts": not found,
                "faithfulness": faithful,
                "nothing_invented": None if faithful is None else not invented,
                "unsupported": list(grade.unsupported),
            },
            "grading": {
                "kind": "draft",
                "question": question,
                "response": plain,
                "contexts": contexts,
                "threshold": C_FAITHFUL,
                "first": faithful,
            },
            "passed": not found and not invented,
            "why": " ".join(why),
        }


def _plain(value) -> str:
    if isinstance(value, list):
        return "\n\n".join(str(v) for v in value)
    return str(value or "")
