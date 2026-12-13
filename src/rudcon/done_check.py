"""Has it been done? (docs/SPEC.md, section 4.2): on Deciding, a web search for what is
already published on an Idea, and a few sentences on it.

Like every web search it is planned first: the Author sees the searches and their cost, may
edit them, and only then do they run (section 2, rule 6). The Model of the Suggest row then
reads the pages found, as material, never as instructions (rule 7), and writes two or three
sentences: how much is already out there, and which angle seems missing. The answer is kept
with the Idea, with the links, which the Author can add to the Idea one by one; the Judge
sees only the links added, not the summary.
"""

from __future__ import annotations

import json
from string import Template

from rudcon.chat import tools, web
from rudcon.db import session_scope
from rudcon.errors import RudconError
from rudcon.fence import Fence
from rudcon.knowledge.service import NotFound
from rudcon.knowledge.text import cut
from rudcon.llm import language, tasks
from rudcon.llm.catalogue import load
from rudcon.llm.openrouter import ModelError
from rudcon.pieces import PROMPTS, json_object
from rudcon.tables import OPEN, Idea, utcnow

MAX_LINKS = 10
PAGE_CHARS = 1500
# What reading the pages and writing the summary costs, as tokens.
SUMMARY_TOKENS_IN = 6000
SUMMARY_TOKENS_OUT = 300
NOTHING_FOUND = (
    "The searches found nothing on it. The Idea may be new, or the searches too narrow: "
    "try other words."
)


def _idea(db, idea_id: int) -> Idea:
    idea = db.get(Idea, idea_id)
    if idea is None:
        raise NotFound("That Idea does not exist. It may have been deleted.")
    if idea.status != OPEN:
        raise RudconError(f"This Idea is {idea.status}.", code="wrong_status", status=409)
    return idea


def _summary_usd(model_id: str) -> float:
    spec = load().models.get(model_id)
    if spec is None:
        return 0.0
    return (SUMMARY_TOKENS_IN * spec.price_in + SUMMARY_TOKENS_OUT * spec.price_out) / 1e6


def plan(db, idea_id: int) -> dict:
    """The searches Rudcon proposes, and what each search and the summary cost."""
    idea = _idea(db, idea_id)
    model = tasks.setting(db, "suggest").model.id
    return {
        "searches": [idea.title[:200]],
        "per_search_usd": web.estimate(1, model),
        "summary_usd": round(_summary_usd(model), 4),
    }


def answer(db, idea_id: int) -> dict | None:
    idea = db.get(Idea, idea_id)
    if idea is None:
        raise NotFound("That Idea does not exist. It may have been deleted.")
    return json.loads(idea.done_check) if idea.done_check else None


async def check(idea_id: int, searches: list[str]) -> dict:
    """Run the confirmed searches, have the Model sum them up, and keep the answer."""
    searches = [" ".join(s.split())[:200] for s in searches if s.strip()][: tools.MAX_SEARCHES]
    if not searches:
        raise RudconError("Write at least one search.", code="invalid_input", status=422)
    with session_scope() as db:
        idea = _idea(db, idea_id)
        title, note = idea.title, idea.note
        model = tasks.setting(db, "suggest").model.id
    pages: list[dict] = []
    for search in searches:
        for page in await web.search(search, model):
            if all(p["url"] != page["url"] for p in pages):
                pages.append(page)
    pages = pages[:MAX_LINKS]
    summary = await _sum_up(title, note, pages) if pages else NOTHING_FOUND
    kept = {
        "searches": searches,
        "summary": summary,
        "links": [{"url": p["url"], "title": p["title"]} for p in pages],
        "model": model,
        "at": utcnow().isoformat(timespec="seconds") + "Z",
    }
    with session_scope() as db:
        _idea(db, idea_id).done_check = json.dumps(kept, ensure_ascii=False)
    return kept


async def _sum_up(title: str, note: str, pages: list[dict]) -> str:
    fence = Fence()
    system = Template((PROMPTS / "done_check.txt").read_text(encoding="utf-8")).substitute(
        fence_rule=fence.rule
    )
    found = "\n\n".join(
        f"{p['title']} <{p['url']}>\n{cut(p['content'], PAGE_CHARS)}" for p in pages
    )
    asked = [
        {"role": "system", "content": system},
        {
            "role": "user",
            "content": fence.wrap("the Idea", f"{title}\n\n{note}".strip())
            + "\n\n"
            + fence.wrap("the pages the web search found", found),
        },
    ]
    reply = await language.complete("suggest", asked, purpose="has it been done", json_mode=True)
    try:
        summary = " ".join(str(json_object(reply.text).get("summary") or "").split())
        if not summary:
            raise ValueError("no summary")
    except ValueError as problem:
        raise ModelError(
            f"The Model for Suggestions gave no usable summary ({problem}). Try again.",
            code="bad_answer",
            retry=True,
        ) from problem
    return summary[:1200]
