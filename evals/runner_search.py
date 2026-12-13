"""Part A of the Evaluation: search. Each question of the Golden set is put to Rudcon's own
search, once per search set-up asked for, and the case passes when the passage that answers
it is among the first five results.

Asked for by the name "strength", part A also measures how strong a match is: what the
knowledge_base Tool would give a Model for each question, and how close in meaning each of
those passages is. It asks the questions the Knowledge base cannot answer too, so that the
passages given when there is nothing to find stand beside the right ones.

`SearchPart` is one of the classes `Runner` (evals.runner) is made of: its methods are
the Runner's own, and `self` in them is the Runner.
"""

from __future__ import annotations

from evals.env import EvalError
from rudcon.chat import tools
from rudcon.knowledge import index
from rudcon.knowledge import service as knowledge

# The search set-ups part A can measure, each as what it passes to Rudcon's search. "today"
# is search as Rudcon ships it: by words and by meaning, merged by rank, no optional step.
SEARCH_SETUPS: dict[str, dict] = {
    "today": {},
    "words": {"by": "words"},
    "meaning": {"by": "meaning"},
    "reworded": {"reword": True},
    "reordered": {"reorder": True},
    "reworded+reordered": {"reword": True, "reorder": True},
}
# Not a set-up of search: today's search once more, measured for how strong a match is.
# Asked for by this name beside the set-ups; its rows carry it as their variant, and the
# report shows them in a table of their own.
STRENGTH = "strength"


class SearchPart:
    # ── A: search ─────────────────────────────────────────────────────────────────────

    async def part_a(self) -> None:
        # A set-up other than today's is the row's variant, so the report keeps it apart.
        jobs = [
            lambda c=c, s=s: self.case(
                "A",
                c,
                None,
                lambda c=c, s=s: self.search_case(c, s),
                variant=None if s == "today" else s,
            )  # fmt: skip
            for s in self.options.search_setups
            if s != STRENGTH
            for c in self.golden["A"]
        ]
        if STRENGTH in self.options.search_setups:
            jobs += [
                lambda c=c: self.case(
                    "A", c, None, lambda c=c: self.strength_case(c), variant=STRENGTH
                )
                for c in [*self.golden["A"], *self.golden.get("U", [])]
            ]
        await self._gather(jobs)

    async def search_case(self, case: dict, setup: str = "today") -> dict:
        steps = {"reword": False, "reorder": False, **SEARCH_SETUPS[setup]}
        found = await knowledge.search(
            case["subject_id"], case["question"], mine=None, limit=20, **steps
        )
        top = found.hits[:5]
        ids = [hit["passage_id"] for hit in top]
        rank = ids.index(case["passage_id"]) + 1 if case["passage_id"] in ids else None
        near = any(i in ids for i in [case["passage_id"], *case.get("neighbours", [])])
        same_document = any(hit["document_id"] == case["document_id"] for hit in top)
        if rank:
            why = ""
        elif same_document:
            why = "Its document was among the first five, but not the passage itself."
        else:
            why = "Neither the passage nor its document was among the first five."
        return {
            "input": {"question": case["question"], "subject": case["subject"]},
            "expected": {
                "document": case["document_title"],
                "passage": case["passage_text"],
                "answer": case.get("expected_answer", ""),
            },
            "output": {
                "first_five": [_hit(h) for h in top],
                "words_only_because": found.words_only_because,
                "reworded_as": found.reworded_as,
                "reordered": found.reordered,
                "helper_problem": found.helper_problem,
            },
            "scores": {
                "rank": rank,
                "hit": bool(rank),
                "near_hit": near,
                "same_document": same_document,
            },
            "passed": bool(rank),
            "why": why,
        }

    async def strength_case(self, case: dict) -> dict:
        """The passages the knowledge_base Tool would give a Model for the question, each
        with how close in meaning it is. A case of the questions the Knowledge base cannot
        answer names no passage: every passage given for it is one too many."""
        found = await knowledge.search(
            case["subject_id"],
            case["question"],
            mine=None,
            limit=tools.FOUND_PER_SUBJECT,
            reword=False,
            reorder=False,
        )
        if found.words_only_because:
            raise EvalError(
                "The search went by words only, so there is no match by meaning to measure: "
                f"{found.words_only_because}"
            )
        given = found.hits[: tools.PASSAGES_GIVEN]
        right = case.get("passage_id")
        ids = [hit["passage_id"] for hit in given]
        rank = ids.index(right) + 1 if right in ids else None

        def kind(hit: dict) -> str:
            if right is None:
                return "no answer"
            if hit["passage_id"] == right:
                return "right"
            return "same document" if hit["document_id"] == case["document_id"] else "other"

        if right is None:
            expected = {"why_unanswerable": case.get("why_unanswerable", "")}
            why = ""
        else:
            expected = {"document": case["document_title"], "passage": case["passage_text"]}
            why = "" if rank else "The right passage was not among the passages given."
        return {
            "input": {"question": case["question"], "subject": case["subject"]},
            "expected": expected,
            "output": {
                "given": [
                    {
                        **_hit(hit),
                        "found_by": hit["found_by"],
                        "meaning_score": hit["meaning_score"],
                        "is": kind(hit),
                    }
                    for hit in given
                ]
            },
            "scores": {"answerable": right is not None, "rank": rank, "hit": bool(rank)},
            # Nothing to fail for a question with no answer: the passages given are the finding.
            "passed": bool(rank) or right is None,
            "why": why,
        }


def _hit(hit: dict) -> dict:
    snippet = hit.get("snippet", "").replace(index.MARK_OPEN, "").replace(index.MARK_CLOSE, "")
    return {
        "passage_id": hit["passage_id"],
        "document_id": hit["document_id"],
        "title": hit["title"],
        "heading": hit.get("heading", ""),
        "snippet": snippet[:300],
    }
