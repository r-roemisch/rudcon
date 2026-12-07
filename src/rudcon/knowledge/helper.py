"""Two optional steps around a search, each done by a small language Model
(docs/SPEC.md, section 6.7).

Reword: the question as two more searches, one in plain search words and one in the other
language (German for an English question, English for any other), so a document is found
whatever words or language it uses. Every wording is searched, and the results are merged
by rank.

Reorder: the Model reads the question and the first passages found, and puts them in order
of how well they answer it. Search by words and by meaning compare the question with each
passage on its own; a Model that reads both can tell which passage holds the answer.

Each costs one Model call per search, so both are off unless switched on in .env
(RUDCON_SEARCH_REWORD, RUDCON_SEARCH_REORDER). The Evaluation measures them as search
set-ups (evals/README.md). A step that fails is left out, and the search says so.
"""

from __future__ import annotations

from rudcon.config import get_settings
from rudcon.fence import Fence
from rudcon.llm import language
from rudcon.llm.catalogue import load
from rudcon.llm.openrouter import ModelError

# What the ledger files these calls under; it is not a task of the Models page.
TASK = "search"
# How many of the passages found the Model puts in order, and how much of each it reads.
REORDER_FIRST = 12
PASSAGE_CHARS = 900
WORDING_CHARS = 300
# Room for the answer. Both answers are a line or two, but a small Model that thinks first
# spends part of its room on that: with 400 it ran out before answering in the first trial.
ANSWER_TOKENS = 2000


def _spec():
    wanted = get_settings().search_helper_model
    spec = load().models.get(wanted)
    if spec is None or spec.kind != "language":
        raise ModelError(
            f"The search helper needs a language Model from models.toml; "
            f"RUDCON_SEARCH_HELPER_MODEL names {wanted!r}.",
            code="wrong_kind",
        )
    return spec


def _json(text: str) -> dict:
    from rudcon.pieces import json_object  # here, not above: pieces imports the Knowledge base

    return json_object(text)


def reword_messages(query: str, fence: Fence) -> list[dict]:
    rules = [
        "You help search an author's collection of documents. You are given one question.",
        "Write it as two more searches:",
        '- "plain": the words a document that answers the question would use, as one short '
        "line without filler words;",
        '- "other_language": the question in the other language: in German when it is in '
        "English, in English when it is in German or any other language.",
        "Keep names, numbers and technical terms as they are. Do not answer the question.",
        fence.rule,
        "Answer with one JSON object and nothing else:",
        '{"plain": "...", "other_language": "..."}',
    ]
    return [
        {"role": "system", "content": "\n".join(rules)},
        {"role": "user", "content": fence.wrap("the question", query)},
    ]


async def reword(query: str) -> list[str]:
    """Up to two more wordings of the question to search with, never the question itself."""
    answer = await language.call(
        _spec(), reword_messages(query, Fence()), task=TASK, purpose="search: reword",
        json_mode=True, max_tokens=ANSWER_TOKENS,
    )  # fmt: skip
    parsed = _json(answer.text)
    wordings: list[str] = []
    for key in ("plain", "other_language"):
        wording = " ".join(str(parsed.get(key) or "").split())[:WORDING_CHARS]
        known = [query.lower(), *(w.lower() for w in wordings)]
        if wording and wording.lower() not in known:
            wordings.append(wording)
    return wordings


def reorder_messages(query: str, passages: list[tuple[str, str]], fence: Fence) -> list[dict]:
    """`passages` are (title, text), named S1, S2, ... in the order given."""
    rules = [
        "You put search results in order for an author. You are given a question and the "
        "passages a search found for it, each named like S3.",
        "Order the names from the passage that answers the question best to the one that "
        "helps least. A passage that states the answer comes before one that only shares "
        "its topic or its words.",
        "List every name once. Do not answer the question, and do not add names.",
        fence.rule,
        "Answer with one JSON object and nothing else:",
        '{"order": ["S3", "S1", "S2"]}',
    ]
    parts = [fence.wrap("the question", query)]
    parts += [
        fence.wrap(f"S{number}: {title}", text[:PASSAGE_CHARS])
        for number, (title, text) in enumerate(passages, start=1)
    ]
    return [
        {"role": "system", "content": "\n".join(rules)},
        {"role": "user", "content": "\n\n".join(parts)},
    ]


async def reorder(query: str, passages: list[tuple[str, str]]) -> list[int]:
    """The passages' positions (0 for the first given) in the order the Model put them.
    A name it made up or repeated is dropped; one it left out is not in the list."""
    answer = await language.call(
        _spec(), reorder_messages(query, passages, Fence()), task=TASK,
        purpose="search: reorder", json_mode=True, max_tokens=ANSWER_TOKENS,
    )  # fmt: skip
    named = _json(answer.text).get("order")
    if not isinstance(named, list):
        raise ValueError("it gave no order")
    order: list[int] = []
    for name in named:
        text = str(name).strip().upper()
        if text.startswith("S") and text[1:].isdigit():
            position = int(text[1:]) - 1
            if 0 <= position < len(passages) and position not in order:
                order.append(position)
    if not order:
        raise ValueError("it named none of the passages")
    return order
