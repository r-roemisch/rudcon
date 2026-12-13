"""The shipped and an improved version of a prompt file (docs/SPEC.md, section 17,
"Prompts").

`shipped` is what Rudcon uses today. `improved` is a rewrite of one prompt file, kept in
evals/prompts/ as <name>.improved.txt and run against the Golden set so the better one can
be kept. While it is in use, it stands in for the shipped file in this process alone
(rudcon.prompt_files.in_place_of): the Model is given it, and the version of the task's
instructions is taken from it (rudcon.prompt_versions).

Three prompt files can be tried this way: adapt_system (drafting a Piece), suggest_system
(the Suggestion run's rules) and chat_system (the chat's rules). Only drafting has an
improved version waiting today. The chat's and the Suggestion run's were measured, kept,
and are now the shipped files: to try another, write it to evals/prompts/.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from string import Template

from evals.env import EvalError
from rudcon import prompt_files

PROMPTS = Path(__file__).parent / "prompts"
VARIANTS = ("shipped", "improved")


def _values(template: Template) -> set[str]:
    """The values a prompt file takes, such as $fence_rule."""
    return set(re.findall(r"\$(\w+)", template.template))


def improved(name: str) -> Template:
    """The improved version of the prompt file `name`. It must take the same values as the
    shipped one, or the Model would be asked with a gap in its instructions."""
    file = PROMPTS / f"{name}.improved.txt"
    if not file.is_file():
        raise EvalError(
            f"There is no improved version of {name}: write one to "
            f"evals/prompts/{name}.improved.txt, with the values the shipped file takes."
        )
    template = Template(file.read_text(encoding="utf-8"))
    shipped = _values(prompt_files.prompt(name))
    if _values(template) != shipped:
        raise EvalError(
            f"evals/prompts/{name}.improved.txt must take the same values as the shipped "
            f"file: {', '.join('$' + value for value in sorted(shipped))}."
        )
    return template


@contextmanager
def _in_use(name: str, variant: str) -> Iterator[None]:
    if variant == "shipped":
        yield
        return
    with prompt_files.in_place_of(name, improved(name).template):
        yield


def adapt_prompt(variant: str):
    """Drafting Pieces with this version of src/rudcon/prompts/adapt_system.txt."""
    return _in_use("adapt_system", variant)


def suggest_prompt(variant: str):
    """Suggestion runs with this version of src/rudcon/prompts/suggest_system.txt."""
    return _in_use("suggest_system", variant)


def chat_prompt(variant: str):
    """Chat turns with this version of src/rudcon/prompts/chat_system.txt."""
    return _in_use("chat_system", variant)
