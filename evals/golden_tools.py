"""The Golden set's cases about Tools: for part F, the Suggestion runs with the Tools each
may use; for part G, questions whose right first step is clearly one Tool."""

from __future__ import annotations

import random
from collections.abc import Callable

from evals.golden_copy import documents, subject_rows
from evals.golden_writer import Writer
from rudcon.chat import tools as chat_tools
from rudcon.pieces import json_object

# ── F: Suggestion runs ────────────────────────────────────────────────────────────────

F_TOOLS = ["knowledge_base", "archive", "statistics", "ideas"]


def make_suggestion_runs(n: int, web_runs: int) -> list[dict]:
    subjects = subject_rows()
    runs = []
    for i in range(n):
        subject = subjects[i % len(subjects)]
        runs.append(
            {
                "part": "F",
                "checked": False,
                "subject_id": subject["id"],
                "subject": subject["name"],
                "tools": list(F_TOOLS),
                "web": False,
            }
        )
    for i in range(web_runs):
        subject = subjects[(n + i) % len(subjects)]
        runs.append(
            {
                "part": "F",
                "checked": False,
                "subject_id": subject["id"],
                "subject": subject["name"],
                "tools": [*F_TOOLS, "web_search"],
                "web": True,
            }
        )
    return [{"id": f"F-{n:02d}", **r} for n, r in enumerate(runs, start=1)]


# ── G: the right Tool ─────────────────────────────────────────────────────────────────

G_TOOLS = {"knowledge_base": 10, "web_search": 5, "archive": 5, "statistics": 5, "ideas": 5}

G_WHEN = {
    "knowledge_base": "the answer is in the author's saved documents on these topics: {titles}",
    "web_search": "it is about news or developments from the last few days, which no saved "
    "document could cover",
    "archive": "it asks what the author has already published: a list, how many, or when",
    "statistics": "it asks how the author's Channels or published Pieces are doing: audience, "
    "reach, views or followers",
    "ideas": "it asks which Ideas the author already has, or whether they already have one "
    "on something",
}

G_USER = """An author writes about these Subjects: {subjects}. Beside their draft is an \
assistant with these Tools:
{tools}

Write {n} questions the author might type to the assistant where the right first step is \
clearly the Tool "{tool}", because {when}. Do not name the Tool, and do not make the question \
fit another Tool as well. Mix the Subjects. At most 25 words each.

Answer with one JSON object: {{"questions": [{{"question": "...", "subject": "<one of the \
Subject names>"}}]}}"""


def g_plan(n: int) -> dict[str, int]:
    if n >= sum(G_TOOLS.values()):
        return dict(G_TOOLS)
    plan: dict[str, int] = {}
    keys = list(G_TOOLS)
    for i in range(n):
        plan[keys[i % len(keys)]] = plan.get(keys[i % len(keys)], 0) + 1
    return plan


async def make_tool_cases(
    n: int, write: Writer, rng: random.Random, writer: str, log: Callable[[str], None]
) -> list[dict]:
    subjects = subject_rows()
    by_name = {s["name"].lower(): s for s in subjects}
    described = "\n".join(f"- {t.key}: {t.what}" for t in chat_tools.TOOLS.values())
    titles = [d["title"] for d in documents()]
    made = []
    for tool, count in g_plan(n).items():
        when = G_WHEN[tool].format(titles="; ".join(rng.sample(titles, min(25, len(titles)))))
        asked = [
            {
                "role": "user",
                "content": G_USER.format(
                    subjects="; ".join(s["name"] for s in subjects),
                    tools=described,
                    n=count,
                    tool=tool,
                    when=when,
                ),
            }
        ]
        try:
            answer = json_object(
                await write(writer, asked, "golden set: tool question", True, 2500)
            )
        except ValueError:
            continue
        for item in (answer.get("questions") or [])[:count]:
            if not isinstance(item, dict) or not str(item.get("question") or "").strip():
                continue
            subject = by_name.get(str(item.get("subject") or "").lower(), subjects[0])
            made.append(
                {
                    "part": "G",
                    "checked": False,
                    "subject_id": subject["id"],
                    "subject": subject["name"],
                    "question": item["question"].strip(),
                    "expected_tool": tool,
                    "also_right": [],
                }
            )
            log(f"G  {tool:15} {item['question'][:70]}")
    return [{"id": f"G-{n:02d}", **c} for n, c in enumerate(made, start=1)]
