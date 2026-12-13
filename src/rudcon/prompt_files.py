"""Rudcon's prompt files (src/rudcon/prompts): the instructions it ships, read in one place.

Every part of Rudcon that gives a Model instructions from a file reads it with `prompt`.
So there is one door to them: `rudcon.prompt_versions` takes the version of a task's
instructions from what `prompt` gives, and the Evaluation tries another version of a file
for one run with `in_place_of`. What is put in place is then what the Model is given, and
what the version is taken from.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from string import Template

PROMPTS = Path(__file__).parent / "prompts"

# Texts standing in for prompt files, by name: for one Evaluation run, in this process only.
_in_place: dict[str, str] = {}


def prompt(name: str) -> Template:
    """The prompt file `name`, as a template to fill."""
    text = _in_place.get(name)
    if text is None:
        text = (PROMPTS / f"{name}.txt").read_text(encoding="utf-8")
    return Template(text)


@contextmanager
def in_place_of(name: str, text: str) -> Iterator[None]:
    """While this lasts, `text` is read where the prompt file `name` would be. The file
    itself is not touched, and the shipped text is back afterwards."""
    if not (PROMPTS / f"{name}.txt").is_file():
        raise FileNotFoundError(f"There is no prompt file named {name}.")
    before = _in_place.get(name)
    _in_place[name] = text
    try:
        yield
    finally:
        if before is None:
            _in_place.pop(name, None)
        else:
            _in_place[name] = before
