"""Part F of the Evaluation: Suggestion runs. Each run of the Golden set is started as the
Author would start it, and its web searches are confirmed as planned. A run passes when every
reason has at most 15 words, every source is real and no Suggestion repeats an existing Idea.

`SuggestionsPart` is one of the classes `Runner` (evals.runner) is made of: its methods are
the Runner's own, and `self` in them is the Runner.
"""

from __future__ import annotations

import json

from sqlalchemy import select

from evals import meter, variants, workspace
from evals.grading import REPEATS_IDEA
from evals.texts import words
from rudcon.db import session_scope
from rudcon.suggest import service as suggest_service
from rudcon.suggest.agent import IDEA_REF
from rudcon.tables import Document, Idea, Suggestion, SuggestionRun


class SuggestionsPart:
    # ── F: Suggestions ────────────────────────────────────────────────────────────────

    async def part_f(self) -> None:
        if self.options.suggest_model:
            workspace.set_model("suggest", self.options.suggest_model)
        model = workspace.task_model("suggest")
        with variants.suggest_prompt(self.options.suggest_prompt):
            for case in self.golden["F"]:  # one run at a time: Rudcon allows no more
                await self.case(
                    "F",
                    case,
                    model,
                    lambda c=case: self.suggestion_case(c),
                    variant=self.options.suggest_prompt,
                )

    async def suggestion_case(self, case: dict) -> dict:
        await suggest_service.start([case["subject_id"]], case["tools"])
        with session_scope() as db:
            run = db.scalars(select(SuggestionRun).order_by(SuggestionRun.id.desc())).first()
            run_id, status = run.id, run.status
            plan = json.loads(run.search_plan or "{}")
        searched: list[str] = []
        if status == "waiting":
            searched = plan.get("searches", [])
            await suggest_service.confirm_search(run_id, searched)  # confirmed as planned
        with session_scope() as db:
            run = db.get(SuggestionRun, run_id)
            status, error = run.status, run.error
            made = db.scalars(select(Suggestion).where(Suggestion.run_id == run_id)).all()
            suggestions = [
                {
                    "title": s.title,
                    "note": s.note,
                    "reason": s.reason,
                    "rests_on": json.loads(s.rests_on or "[]"),
                }
                for s in made
            ]
            ideas = [
                i.title
                for i in db.scalars(select(Idea).order_by(Idea.id))
                if not i.title.startswith("Evaluation")
            ]
            idea_ids = set(db.scalars(select(Idea.id)))
            document_ids = set(db.scalars(select(Document.id)))
        log = meter.current()
        row = {
            "input": {
                "subject": case["subject"],
                "tools": case["tools"],
                "web_searches_confirmed": searched,
            },
            "expected": {
                "answer": "Every reason at most 15 words, every source real, no "
                "Suggestion repeating an existing Idea."
            },
        }
        if status != "done":
            return {
                **row,
                "output": {"status": status, "error": error},
                "scores": {},
                "passed": False,
                "why": f"The run did not finish ({status}): {error}",
            }
        long_reasons = [s["reason"] for s in suggestions if words(s["reason"]) > 15]
        unreal = unreal_sources(log, suggestions, idea_ids, document_ids)
        repeats = []
        for item in suggestions:
            grade = await self.grader.yes_no(
                "repeats_idea",
                REPEATS_IDEA,
                suggestion=f"{item['title']}: {item['note']}",
                ideas="\n".join(ideas) or "(none)",
            )
            item["repeats_existing_idea"] = bool(grade.value)
            item["repeat_reason"] = grade.reason
            if grade.value:
                repeats.append(item["title"])
        why = []
        if long_reasons:
            why.append(f"{len(long_reasons)} reason(s) longer than 15 words.")
        if unreal:
            why.append(f"Sources that do not exist: {', '.join(unreal[:5])}.")
        if repeats:
            why.append(f"Repeats an existing Idea: {'; '.join(repeats[:3])}.")
        return {
            **row,
            "output": {"status": status, "suggestions": suggestions, "existing_ideas": ideas},
            "scores": {
                "suggestions": len(suggestions),
                "reasons_short": not long_reasons,
                "sources_real": not unreal,
                "no_repeats": not repeats,
            },
            "passed": not long_reasons and not unreal and not repeats,
            "why": " ".join(why),
        }


def unreal_sources(
    log: meter.CaseLog | None, suggestions: list[dict], idea_ids: set[int], document_ids: set[int]
) -> list[str]:
    """What a Suggestion run claimed to rest on that does not exist: an id no Tool gave it,
    an Idea or document that is not there, a web address no search returned."""
    passages = {p["id"]: p for p in (log.passages if log else [])}
    web = {p.get("url") for p in passages.values() if p.get("kind") == "web"}
    unreal = []
    written = [a for a in (log.actions if log else []) if isinstance(a.get("suggestions"), list)]
    for item in written[-1]["suggestions"] if written else []:
        for ref in (item.get("rests_on") or []) if isinstance(item, dict) else []:
            ref = str(ref).strip()
            match = IDEA_REF.match(ref)
            if ref in passages or (match and int(match.group(1)) in idea_ids):
                continue
            unreal.append(ref)
    for item in suggestions:
        for ref in item["rests_on"]:
            if ref.get("kind") == "document" and ref.get("document_id") not in document_ids:
                unreal.append(f"document {ref.get('document_id')}")
            if ref.get("kind") == "idea" and ref.get("idea_id") not in idea_ids:
                unreal.append(f"Idea {ref.get('idea_id')}")
            if ref.get("kind") == "web" and ref.get("url") not in web:
                unreal.append(ref.get("url") or "a web page")
    return sorted(set(unreal))
