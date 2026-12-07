"""Part A of the Evaluation: search. Each question of the Golden set is put to Rudcon's own
search, once per search set-up asked for, and the case passes when the passage that answers
it is among the first five results.

`SearchPart` is one of the classes `Runner` (evals.runner) is made of: its methods are
the Runner's own, and `self` in them is the Runner.
"""

from __future__ import annotations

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
            for c in self.golden["A"]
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


def _hit(hit: dict) -> dict:
    snippet = hit.get("snippet", "").replace(index.MARK_OPEN, "").replace(index.MARK_CLOSE, "")
    return {
        "passage_id": hit["passage_id"],
        "document_id": hit["document_id"],
        "title": hit["title"],
        "heading": hit.get("heading", ""),
        "snippet": snippet[:300],
    }
