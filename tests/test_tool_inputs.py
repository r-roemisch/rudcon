"""What a Model gives a Tool is checked before the Tool runs (docs/SPEC.md, section 6.1):
an input with one plain meaning is put right, one with none is refused and the Model is
told why, and a refused input is a step but not a use of the Tool."""

from __future__ import annotations

import json
import re

import pytest
from pydantic import ValidationError

from rudcon.chat import tools
from tests.test_chat import _send, scripted  # noqa: F401  (a fixture)
from tests.test_pieces import _finished
from tests.test_suggest import SUGGESTION, _start, run  # noqa: F401  (a fixture)

# ── Put right ─────────────────────────────────────────────────────────────────────────


def test_one_search_written_as_a_line_of_text_is_one_search():
    asked = tools.WebSearchInput.model_validate({"searches": "latest AI agent attacks"})
    assert asked.searches == ["latest AI agent attacks"]  # before: 'l', 'a', 't'


def test_searches_are_tidied_cut_and_kept_to_three():
    asked = tools.WebSearchInput.model_validate(
        {"searches": ["  agent   leaks ", "", "   ", "x" * 300, "third", "fourth"]}
    )
    assert asked.searches == ["agent leaks", "x" * 200, "third"]


@pytest.mark.parametrize("given", [{}, {"searches": None}, {"searches": []}, {"other": 1}])
def test_no_searches_is_no_plan_and_the_tool_falls_back(given):
    assert tools.WebSearchInput.model_validate(given).searches == []


@pytest.mark.parametrize("read, number", [(12, 12), ("12", 12), (" 12 ", 12), (12.0, 12)])
def test_an_ideas_number_is_read_however_it_was_written(read, number):
    assert tools.ArchiveInput.model_validate({"read": read}).read == number


@pytest.mark.parametrize("given", [{}, {"read": None}])
def test_the_archive_lists_when_no_number_is_given(given):
    assert tools.ArchiveInput.model_validate(given).read is None


def test_a_query_is_tidied_and_cut():
    asked = tools.QueryInput.model_validate({"query": "  prompt \n injection " + "x" * 400})
    assert asked.query.startswith("prompt injection x") and len(asked.query) == 300


# ── Refused ───────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "given",
    [5, True, {"q": "agent attacks", "n": 3}, ["one", 2], [["one", "two"]]],
)
def test_searches_that_are_not_lines_of_text_are_refused(given):
    with pytest.raises(ValidationError) as refused:
        tools.WebSearchInput.model_validate({"searches": given})
    assert tools.why_refused(refused.value) == (
        '"searches" must be a list of searches, each a line of text'
    )


@pytest.mark.parametrize("given", [{}, {"query": None}, {"query": "  "}, {"query": ["a", "b"]}])
def test_a_missing_or_wrong_query_is_refused_and_never_searched_as_a_word(given):
    with pytest.raises(ValidationError) as refused:  # before: null searched for "None"
        tools.QueryInput.model_validate(given)
    assert tools.why_refused(refused.value) == '"query" must be the words to look for, as text'


@pytest.mark.parametrize(
    "read", [0, -3, 2**31, "12345678901234567890", "twelve", "²", 12.5, True, [12], {"id": 12}]
)
def test_a_number_that_is_no_ideas_number_is_refused(read):
    with pytest.raises(ValidationError) as refused:
        tools.ArchiveInput.model_validate({"read": read})
    assert tools.why_refused(refused.value) == (
        '"read" must be the number of an Idea from the list, like 12'
    )


# ── A Tool's description and its input model agree ────────────────────────────────────


@pytest.mark.parametrize("tool", tools.TOOLS.values(), ids=lambda tool: tool.key)
def test_every_input_a_tools_description_shows_is_one_it_takes(tool):
    shown = re.findall(r"\{[^{}]*\}", tool.what.partition("Input:")[2])
    assert shown, f"{tool.key} shows no input"
    for example in shown:
        tool.takes.model_validate(json.loads(example))


# ── In a turn and in a run ────────────────────────────────────────────────────────────


def test_the_author_is_shown_the_one_search_not_its_letters(client, scripted):  # noqa: F811
    scripted({"use": "web_search", "input": {"searches": "latest AI agent attacks"}})
    waiting = _send(client, _finished(client), "Anything new?", tools=["web_search"]).json()[
        "messages"][1]  # fmt: skip
    assert waiting["status"] == "waiting"
    assert waiting["search_plan"]["searches"] == ["latest AI agent attacks"]


def test_a_refused_input_tells_the_model_why_and_leaves_the_tool_its_use(client, scripted):  # noqa: F811
    script = scripted(
        {"use": "web_search", "input": {"searches": 5}},  # before: the turn failed
        {"use": "web_search", "input": {"searches": ["agent data leaks 2026"]}},
        {"answer": "A 2026 report backs this [W1].", "used": ["W1"]},
    )
    waiting = _send(client, _finished(client), "Is there recent evidence?",
                    tools=["web_search"]).json()["messages"][1]  # fmt: skip
    # The second step: told what was wrong, and web search is still offered.
    system, material = (m["content"] for m in script.chat[1]["messages"])
    assert (
        'The input for web_search could not be used: "searches" must be a list of searches, '
        "each a line of text. Use the Tool again with an input it takes, or answer."
    ) in material
    assert "- web_search:" in system
    # The corrected input waits for the Author like any web search.
    assert waiting["status"] == "waiting"
    assert waiting["search_plan"]["searches"] == ["agent data leaks 2026"]
    assert script.web == []
    assert waiting["trail"] == []  # a refused input is nothing the Author needs to read

    confirmed = {"searches": ["agent data leaks 2026"]}
    done = client.post(f"/api/chat/{waiting['id']}/search", json=confirmed).json()["messages"][1]
    assert done["status"] == "done"
    assert done["trail"] == ["Searched the web for “agent data leaks 2026”"]


def test_a_refused_input_is_a_step_but_not_a_use():
    refused = {"tool": "web_search", "input": {"searches": 5}, "text": "", "trail": "",
               "passages": [], "refused": True}  # fmt: skip
    ran = {"tool": "knowledge_base", "input": {"query": "x"}, "text": "", "trail": "",
           "passages": []}  # fmt: skip
    assert tools.uses([refused, ran], "web_search") == 0
    assert tools.used([refused, ran]) == {"knowledge_base"}
    left = tools.available(["web_search"], [refused], steps=1, max_steps=6)
    assert [tool.key for tool in left] == ["web_search"]


def test_a_refused_archive_number_reads_nothing_and_says_why(client, scripted):  # noqa: F811
    script = scripted(
        {"use": "archive", "input": {"read": "the first one"}},
        {"answer": "I could not read it."},
    )
    done = _send(client, _finished(client), "What did I publish?", tools=["archive"]).json()[
        "messages"][1]  # fmt: skip
    assert done["status"] == "done"
    assert (
        'The input for archive could not be used: "read" must be the number of an Idea from '
        "the list, like 12."
    ) in script.chat[1]["messages"][1]["content"]


def test_in_a_run_a_refused_web_search_is_not_the_ticked_web_search(client, run):  # noqa: F811
    script = run(
        {"use": "web_search", "input": {"searches": {"topic": "agent security"}}},
        {"suggestions": [{**SUGGESTION, "rests_on": []}]},
    )
    waiting = _start(client, tools=["web_search"]).json()
    # The Model's second answer wrote Suggestions; the web search the Author ticked is still
    # owed, so the run plans it and waits. Before, the refused input would have counted.
    assert waiting["run"]["status"] == "waiting"
    assert waiting["run"]["search_plan"]["searches"]
    assert (
        "Use the Tool again with an input it takes, or write the Suggestions."
        in script.chat[1]["messages"][1]["content"]
    )
    assert script.web == []
