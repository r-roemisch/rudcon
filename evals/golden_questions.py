"""The Golden set's questions for the Knowledge base: for part A, a question with the
passage that answers it (also asked in part B); for part B, questions it cannot answer."""

from __future__ import annotations

import random
from collections.abc import Callable

from evals.golden_copy import documents, passages_of, share_out, spread, subject_rows
from evals.golden_writer import Writer
from evals.texts import usable_passage
from rudcon.pieces import json_object

# ── A: questions with the passage that answers them ───────────────────────────────────

A_SYSTEM = (
    "You write test questions for the search of a personal knowledge base. An author who "
    "writes about the subject below keeps documents in it, and asks questions while writing."
)
A_USER = """Subject: {subject}
Document: {title}

The passage:
<passage>
{text}
</passage>

Write one question that this passage answers well, as the author might ask it.
- It is about what this passage specifically says, not general knowledge about the subject.
- It does not copy a sentence of the passage, and does not mention "the passage", "the \
document" or its title.
- At most 25 words.
If the passage has no clear content worth asking about (references, a table of contents, \
legal boilerplate, garbled text), set "usable" to false.

Answer with one JSON object: {{"usable": true, "question": "...", "answer_in_short": "the \
answer in one sentence, from the passage"}}"""


async def make_search_cases(
    n: int, write: Writer, rng: random.Random, writer: str, log: Callable[[str], None]
) -> list[dict]:
    subjects = subject_rows()
    per_subject = share_out(n, subjects)
    names = {s["id"]: s["name"] for s in subjects}
    order = spread(per_subject, rng)
    made: list[dict] = []
    for subject_id, wanted in per_subject.items():
        docs = order[subject_id]
        used_passages: set[int] = set()
        got, tries, index = 0, 0, 0
        while got < wanted and tries < wanted * 4 and docs:
            doc = docs[index % len(docs)]
            index += 1
            tries += 1
            passages = passages_of(doc["id"])
            usable = [
                p for p in passages if usable_passage(p["text"]) and p["id"] not in used_passages
            ]
            if not usable:
                continue
            chosen = rng.choice(usable)
            used_passages.add(chosen["id"])
            asked = [
                {"role": "system", "content": A_SYSTEM},
                {
                    "role": "user",
                    "content": A_USER.format(
                        subject=names[subject_id], title=doc["title"], text=chosen["text"]
                    ),
                },
            ]
            try:
                answer = json_object(
                    await write(writer, asked, "golden set: search question", True, 1500)
                )
            except ValueError:
                continue
            question = str(answer.get("question") or "").strip()
            if not answer.get("usable", True) or not question:
                continue
            neighbours = [p["id"] for p in passages if abs(p["ordinal"] - chosen["ordinal"]) == 1]
            got += 1
            made.append(
                {
                    "part": "A",
                    "checked": False,
                    "subject_id": subject_id,
                    "subject": names[subject_id],
                    "question": question,
                    "expected_answer": str(answer.get("answer_in_short") or ""),
                    "passage_id": chosen["id"],
                    "neighbours": neighbours,
                    "document_id": doc["id"],
                    "document_title": doc["title"],
                    "document_added": doc["added"],
                    "passage_text": chosen["text"],
                }
            )
            log(f"A  {names[subject_id][:24]:24}  {question[:70]}")
    for number, case in enumerate(made, start=1):
        case["id"] = f"A-{number:03d}"
    return [{"id": c.pop("id"), **c} for c in made]


# ── B: questions the Knowledge base cannot answer ─────────────────────────────────────

U_USER = """An author writes about this Subject: {subject} ({covers}).
Their Knowledge base holds these documents:
{titles}

Write {n} questions on this Subject that none of these documents can answer: about specific \
recent events, named organisations' internal figures, local rules, or products these \
documents would not cover. They must read as real questions a writer on this Subject would \
ask, not trick questions, and not questions about the documents themselves. At most 25 words \
each.

Answer with one JSON object: {{"questions": [{{"question": "...", "why": "why the documents \
cannot answer it"}}]}}"""


async def make_unanswerable(
    n: int, write: Writer, writer: str, log: Callable[[str], None]
) -> list[dict]:
    subjects = subject_rows()
    made = []
    for subject_id, wanted in share_out(n, subjects).items():
        subject = next(s for s in subjects if s["id"] == subject_id)
        titles = "\n".join(f"- {d['title']}" for d in documents(subject_id))
        asked = [
            {
                "role": "user",
                "content": U_USER.format(
                    subject=subject["name"], covers=subject["covers"] or "", titles=titles, n=wanted
                ),
            }
        ]
        try:
            answer = json_object(await write(writer, asked, "golden set: unanswerable", True, 3000))
        except ValueError:
            continue
        for item in (answer.get("questions") or [])[:wanted]:
            if isinstance(item, dict) and str(item.get("question") or "").strip():
                made.append(
                    {
                        "part": "B",
                        "checked": False,
                        "subject_id": subject_id,
                        "subject": subject["name"],
                        "question": item["question"].strip(),
                        "why_unanswerable": str(item.get("why") or ""),
                    }
                )
                log(f"B  {subject['name'][:24]:24}  {item['question'][:70]}")
    return [{"id": f"B-U{n:02d}", **c} for n, c in enumerate(made, start=1)]
