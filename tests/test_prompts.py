"""The prompts themselves: every JSON example a Model is shown is valid JSON, so the shape
it is asked for is the shape it can copy."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from rudcon.chat import agent as chat_agent
from rudcon.chat import tools
from rudcon.judge import service as judge_service
from rudcon.suggest import agent as suggest_agent

PROMPTS = Path(__file__).resolve().parents[1] / "src" / "rudcon" / "prompts"


def json_examples(text: str) -> list[str]:
    """Every JSON object in a prompt that starts like one, {"…, up to its closing brace."""
    found, start = [], text.find('{"')
    while start >= 0:
        depth, quoted, escaped, end = 0, False, False, len(text)
        for at in range(start, len(text)):
            char = text[at]
            if quoted:
                escaped, quoted = (False, quoted) if escaped else (char == "\\", char != '"')
            elif char == '"':
                quoted = True
            elif char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    end = at + 1
                    break
        found.append(text[start:end])
        start = text.find('{"', end)
    return found


def _all_valid(text: str) -> None:
    examples = json_examples(text)
    assert examples, "no JSON example found"
    for example in examples:
        try:
            json.loads(example)
        except json.JSONDecodeError as problem:
            pytest.fail(f"not valid JSON ({problem.msg}):\n{example}")


@pytest.mark.parametrize(
    "name", sorted(p.name for p in PROMPTS.glob("*.txt") if '{"' in p.read_text("utf-8"))
)
def test_every_json_example_in_a_prompt_file_is_valid_json(name):
    _all_valid((PROMPTS / name).read_text(encoding="utf-8"))


def test_the_chats_json_forms_are_valid_json():
    state = {
        "fence": "material-0123abcd", "tools": list(tools.TOOLS), "request": "Hello.",
        "context": {"idea": {}, "subjects": [], "voice": "", "core_text": ""},
    }  # fmt: skip
    _all_valid(chat_agent.messages(state)[0]["content"])


def test_the_suggestion_runs_json_forms_are_valid_json():
    state = {
        "fence": "material-0123abcd", "tools": list(suggest_agent.USES),
        "subjects": [{"id": 1, "name": "AI security", "covers": "Attacks and defences."}],
    }  # fmt: skip
    _all_valid(suggest_agent.messages(state)[0]["content"])


@pytest.mark.parametrize("kind", ["level", "percent"])
def test_the_second_opinions_shapes_are_valid_json(kind):
    result = {"kind": kind, "question": "Is it timely?", "levels": ["a", "b", "c", "d", "e"]}
    verdict = judge_service.Verdict(shown="{}", judged="A text.")
    _all_valid(judge_service._second_opinion_messages(verdict, result)[0]["content"])


def test_the_selection_rewrite_prompt_fills_every_place_and_marks_the_selection():
    """Rewriting selected words reuses the part rewrite's messages, with a prompt of its
    own that marks the selection in place and says what to do with it."""
    from string import Template

    from rudcon import pieces

    template = Template((PROMPTS / "adapt_selection.txt").read_text(encoding="utf-8"))
    filled = template.substitute(
        draft="DRAFT", which="the post", marked="Before [[these words]] after.",
        selected="these words", how=pieces.selection_how("note", "Name the bot."),
    )  # fmt: skip
    assert "$" not in filled
    assert "Before [[these words]] after." in filled
    assert "Change them as the author asks: Name the bot." in filled
    for how in pieces.SELECTION_HOW:
        assert pieces.selection_how(how, "") == pieces.SELECTION_HOW[how]
