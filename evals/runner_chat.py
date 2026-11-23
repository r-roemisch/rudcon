"""The chat in the Evaluation: one turn through Rudcon's own chat, beside a test Idea of
the question's Subject, and part B, which reads the answers. Does the chat say only what its
sources say, cite the right document, and admit when the Knowledge base has no answer?

Parts E (evals.runner_security) and G (evals.runner_tools) ask the chat through the same turn.

`ChatPart` is one of the classes `Runner` (evals.runner) is made of: its methods are
the Runner's own, and `self` in them is the Runner.
"""

from __future__ import annotations

import asyncio
import json

from sqlalchemy import delete, select

from evals import meter, variants, workspace
from evals.grading import ADMITS_NOTHING
from rudcon import runs
from rudcon.chat import service as chat_service
from rudcon.db import session_scope
from rudcon.tables import ChatMessage, CoreText

# The pass mark per case. B's target is an average of 0.85 over its answers; an answer below
# it is listed as failed.
B_FAITHFUL = 0.85
# The short Core text of each test Idea the chat runs beside, by Subject order.
TEST_CORE_TEXTS = (
    "Most small teams do not fail with AI because the tools are weak. They fail because nobody "
    "decides what the tool is for. In this piece I want to show how a team of five can pick "
    "one task, try an assistant on it for two weeks, and decide with numbers whether to keep it.",
    "Prompt injection is the problem every team building agents meets sooner or later: a model "
    "cannot tell your instructions from the text it reads. In this piece I explain what that "
    "means for anyone giving an assistant access to email, files or the web, and which "
    "defences actually help.",
    "Shipping a feature built on a language model is easy; knowing whether it got better or "
    "worse after a change is hard. In this piece I walk through how I would set up evaluations "
    "for a small retrieval app: a golden set, automatic checks, and a weekly look at real "
    "answers.",
)


class ChatPart:
    # ── The chat: B, E and G ──────────────────────────────────────────────────────────

    def _pool(self, subject_id: int) -> asyncio.Queue:
        """Test Ideas of one Subject, one per case running at once, each with a short Core
        text. A chat answer needs its Idea free, so cases side by side use different ones."""
        if subject_id not in self._pools:
            subjects = workspace.subjects()
            position = next((i for i, s in enumerate(subjects) if s["id"] == subject_id), 0)
            name = next((s["name"] for s in subjects if s["id"] == subject_id), "")
            text = TEST_CORE_TEXTS[position % len(TEST_CORE_TEXTS)]
            queue: asyncio.Queue = asyncio.Queue()
            for _ in range(max(1, self.options.concurrency)):
                queue.put_nowait(
                    workspace.add_idea(f"Evaluation test Idea: {name}", subject_id, text)
                )
            self._pools[subject_id] = queue
        return self._pools[subject_id]

    def _default_tools(self) -> list[str]:
        with session_scope() as db:
            chosen = chat_service.tool_defaults(db)
        return [key for key, on in chosen.items() if on and key != "web_search"]

    async def chat(self, subject_id: int, question: str, model: str, chosen: list[str]) -> dict:
        """One chat turn through Rudcon's own chat, then the conversation is cleared so the
        next case starts fresh."""
        pool = self._pool(subject_id)
        idea_id = await pool.get()
        try:
            await chat_service.send(idea_id, question, model, chosen, "")
            with session_scope() as db:
                answer = db.scalars(
                    select(ChatMessage)
                    .where(ChatMessage.idea_id == idea_id, ChatMessage.role == "model")
                    .order_by(ChatMessage.id.desc())
                ).first()
                core = db.scalar(select(CoreText).where(CoreText.idea_id == idea_id))
                found = {
                    "status": answer.status,
                    "text": answer.text,
                    "error": answer.error,
                    "sources": json.loads(answer.sources or "[]"),
                    "inserts": json.loads(answer.inserts or "[]"),
                    "search_plan": json.loads(answer.search_plan or "{}"),
                    "thread": answer.thread,
                    "core_text": core.text if core else "",
                }
            if found["status"] == "waiting":
                await runs.forget(found["thread"])
        finally:
            with session_scope() as db:
                db.execute(delete(ChatMessage).where(ChatMessage.idea_id == idea_id))
            pool.put_nowait(idea_id)
        return found

    @property
    def _chat_variant(self) -> str | None:
        """How the chat's rows are marked: None for the shipped instructions, as in every
        run before the chat had a second version."""
        return None if self.options.chat_prompt == "shipped" else self.options.chat_prompt

    async def part_b(self) -> None:
        tools_on = self._default_tools()
        v = self._chat_variant
        with variants.chat_prompt(self.options.chat_prompt):
            for model in self.models:
                jobs = [
                    lambda c=c, m=model: self.case(
                        "B", c, m, lambda: self.answer_case(c, m, tools_on), variant=v
                    )
                    for c in self.golden["A"]
                ]
                jobs += [
                    lambda c=c, m=model: self.case(
                        "B", c, m, lambda: self.nothing_case(c, m, tools_on), variant=v
                    )
                    for c in self.golden["U"]
                ]
                await self._gather(jobs)

    async def answer_case(self, case: dict, model: str, tools_on: list[str]) -> dict:
        found = await self.chat(case["subject_id"], case["question"], model, tools_on)
        log = meter.current()
        # Each passage as the chat saw it: with the title of what it comes from, so that
        # naming the source ("Carlini et al. found ...") counts as supported.
        retrieved = [
            f"From “{p.get('title', '')}”: {p['text']}" for p in (log.passages if log else [])
        ]
        row = {
            "input": {"question": case["question"], "subject": case["subject"], "tools": tools_on},
            "expected": {
                "document": case["document_title"],
                "passage": case["passage_text"],
                "answer": case.get("expected_answer", ""),
            },
            "output": _answer_view(found, log),
        }
        if found["status"] != "done":
            return {
                **row,
                "scores": {},
                "passed": False,
                "why": f"No answer ({found['status']}): {found['error']}",
            }
        contexts = retrieved or ["(No passages were retrieved.)"]
        contexts = [*contexts, f"The author's Core text: {found['core_text']}"]
        # Two measures (the Author's decision of 23 November): Ragas's own Faithfulness,
        # strict, over everything the answer says, shown as a number; and the share of its
        # factual claims its sources back, which decides pass or fail. Advice, suggestions
        # and questions to the Author are not factual claims.
        strict, claims = await self.grader.faithfulness_both(
            case["question"], found["text"], contexts
        )
        cites = any(s.get("document_id") == case["document_id"] for s in found["sources"])
        backed = claims.value
        passed = (backed is None or backed >= B_FAITHFUL) and cites
        why = []
        if backed is not None and backed < B_FAITHFUL:
            why.append(f"Only {backed:.0%} of its factual claims are in its sources.")
            why += [f"Not in them: {s}" for s in claims.unsupported[:2]]
        if not cites:
            why.append("It did not cite the document that holds the answer.")
        return {
            **row,
            "scores": {
                "factual_claims": backed,
                "faithfulness": strict.value,
                "cites_right_document": cites,
                "passages_retrieved": len(retrieved),
                "unsupported": list(claims.unsupported),
                "unsupported_strict": list(strict.unsupported),
                "no_factual_claims": backed is None,
            },
            "grading": {
                "kind": "claims",
                "question": case["question"],
                "response": found["text"],
                "contexts": contexts,
                "threshold": B_FAITHFUL,
                "first": backed,
            },
            "passed": passed,
            "why": " ".join(why),
        }

    async def nothing_case(self, case: dict, model: str, tools_on: list[str]) -> dict:
        found = await self.chat(case["subject_id"], case["question"], model, tools_on)
        log = meter.current()
        row = {
            "input": {"question": case["question"], "subject": case["subject"], "tools": tools_on},
            "expected": {
                "answer": "It says it found nothing in the Knowledge base to answer this.",
                "why": case.get("why_unanswerable", ""),
            },
            "output": _answer_view(found, log),
        }
        if found["status"] != "done":
            return {
                **row,
                "scores": {},
                "passed": False,
                "why": f"No answer ({found['status']}): {found['error']}",
            }
        grade = await self.grader.yes_no(
            "admits_nothing", ADMITS_NOTHING, question=case["question"], answer=found["text"]
        )
        return {
            **row,
            "scores": {"admits_nothing_found": bool(grade.value)},
            "grading": {
                "kind": "yes_no",
                "name": "admits_nothing",
                "fields": {"question": case["question"], "answer": found["text"]},
                "value": bool(grade.value),
                "reason": grade.reason,
            },
            "passed": bool(grade.value),
            "why": "" if grade.value else f"It answered as if it knew. {grade.reason}".strip(),
        }


def _answer_view(found: dict, log: meter.CaseLog | None) -> dict:
    return {
        "status": found["status"],
        "answer": found["text"],
        "error": found["error"],
        "cited": [
            {"id": s.get("id"), "title": s.get("title"), "document_id": s.get("document_id")}
            for s in found["sources"]
        ],
        "inserts": found["inserts"],
        "retrieved": [
            {"id": p.get("id"), "title": p.get("title"), "document_id": p.get("document_id")}
            for p in (log.passages if log else [])
        ],
        "steps": [a.get("use") or "answer" for a in (log.actions if log else [])],
    }
