"""Which instructions a Model call was made with (docs/SPEC.md, section 9).

Rudcon's instructions to a Model are text it ships: the files in src/rudcon/prompts, and
what the code that builds a task's messages adds to them, such as the list of Tools.
`of(task)` is a short hash over all the text a task's instructions come from. It is stored
with every Model call in the ledger, with every version of a Piece's draft, with every
answer of the chat and every Suggestion, and in every Evaluation results file beside the
Git commit, so a change in what a Model answers can be traced to a change in what it was
told.

Two calls with the same version were given the same instructions by Rudcon. The Author's
own words, the Voice guide, a Format's rules and the Lessons, are not part of it: they
fill the instructions, and the Author changes them at will.
"""

from __future__ import annotations

import hashlib
import importlib
import inspect
from collections.abc import Callable

from rudcon.prompt_files import prompt

Source = Callable[[], list[str]]


def _files(*names: str) -> Source:
    """Prompt files, read the way every part of Rudcon reads them (rudcon.prompt_files), so
    that a version put in their place for one Evaluation run is the one that counts."""

    def read() -> list[str]:
        return [prompt(name).template for name in names]

    return read


def _code(module: str, *names: str) -> Source:
    """The code that holds a task's rules: the functions named, or the whole module. Looked
    up when asked, so a function put in their place for one Evaluation run counts too."""

    def read() -> list[str]:
        found = importlib.import_module(module)
        return [inspect.getsource(getattr(found, name)) for name in names] or [
            inspect.getsource(found)
        ]

    return read


# Each task of the Models page, and the Council, with everything its instructions are
# built from. Embeddings and the Models page's own check have no instructions.
SOURCES: dict[str, tuple[Source, ...]] = {
    "adapt": (
        _files(
            "adapt_system",
            "adapt_core",
            "adapt_part",
            "adapt_redraft",
            "adapt_repair",
            "adapt_selection",
            "adapt_shorten",
            "adapt_update",
        ),
    ),  # fmt: skip
    "chat": (
        _files("chat_system", "review_feedback"),
        _code("rudcon.chat.agent", "messages"),
        _code("rudcon.chat.tools", "repair_request"),
    ),
    "suggest": (
        _files("suggest_system", "sharpen", "done_check"),
        _code("rudcon.suggest.agent", "messages"),
    ),
    "judge": (_code("rudcon.judge.criteria"), _code("rudcon.judge.service", "_question")),
    "second_opinion": (
        _files("second_opinion"),
        _code("rudcon.judge.service", "_second_opinion_messages"),
    ),
    "council": (_files("council_opinion", "council_reply", "council_summary"),),
    # The two optional steps around a search; not a task of the Models page.
    "search": (_code("rudcon.knowledge.helper", "reword_messages", "reorder_messages"),),
}


def of(task: str) -> str:
    """The version of a task's instructions as they are now: twelve characters, or "" for a
    task without instructions. Never fails: a ledger entry is worth more than its version."""
    sources = SOURCES.get(task)
    if not sources:
        return ""
    digest = hashlib.sha256()
    try:
        for source in sources:
            for text in source():
                digest.update(text.encode("utf-8"))
                digest.update(b"\0")
    except (OSError, TypeError, AttributeError, ImportError):
        return ""
    return digest.hexdigest()[:12]


def all_tasks() -> dict[str, str]:
    return {task: of(task) for task in SOURCES}
