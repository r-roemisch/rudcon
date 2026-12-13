"""Rudcon's prompt files are read in one place (rudcon.prompt_files), and the chat's and the
Suggestion run's rules, once written in code, are prompt files that tell the Models the
same as before, to the character."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest

import rudcon
from rudcon import prompt_files
from rudcon.chat import agent as chat_agent
from rudcon.chat import tools
from rudcon.suggest import agent as suggest_agent

# ── One door to the files ─────────────────────────────────────────────────────────────


def test_a_prompt_file_is_read_as_a_template_to_fill():
    template = prompt_files.prompt("chat_system")
    assert template.template == (prompt_files.PROMPTS / "chat_system.txt").read_text("utf-8")
    assert "material-0123abcd" in template.substitute(speaker="", fence_rule="material-0123abcd")


def test_a_text_put_in_a_files_place_is_read_until_it_is_taken_away_again():
    shipped = prompt_files.prompt("sharpen").template
    with prompt_files.in_place_of("sharpen", "Another text."):
        assert prompt_files.prompt("sharpen").template == "Another text."
        with prompt_files.in_place_of("sharpen", "A third."):
            assert prompt_files.prompt("sharpen").template == "A third."
        assert prompt_files.prompt("sharpen").template == "Another text."
        assert prompt_files.prompt("done_check").template != "Another text."
    assert prompt_files.prompt("sharpen").template == shipped


def test_the_shipped_text_is_back_even_when_the_run_breaks():
    shipped = prompt_files.prompt("sharpen").template
    with pytest.raises(RuntimeError):
        with prompt_files.in_place_of("sharpen", "Another text."):
            raise RuntimeError("the run broke")
    assert prompt_files.prompt("sharpen").template == shipped


def test_nothing_can_stand_in_for_a_file_that_does_not_exist():
    with pytest.raises(FileNotFoundError, match="no prompt file named chat_sytem"):
        with prompt_files.in_place_of("chat_sytem", "A typo in the name."):
            pass


def test_no_other_module_reads_the_prompt_files_itself():
    source = Path(rudcon.__file__).parent
    others = [p for p in source.rglob("*.py") if p.name != "prompt_files.py"]
    # The folder is reached as a path (… / "prompts") or by the loader's own name for it.
    reaches_the_folder = re.compile(r'/\s*"prompts"|\bPROMPTS\b')
    opened = [
        str(p.relative_to(source))
        for p in others
        if reaches_the_folder.search(p.read_text("utf-8"))
    ]
    assert opened == []


# ── The chat's and the Suggestion run's rules, moved into files ───────────────────────

FENCE = "material-0123abcd"
FOUND = {
    "tool": "knowledge_base",
    "input": {"query": "prompt injection"},
    "text": "[P1] Field notes — someone else's\nPages can carry instructions.",
    "trail": "Searched the Knowledge base for “prompt injection”",
    "passages": [],
}
CHAT = {
    "fence": FENCE,
    "tools": list(tools.TOOLS),
    "request": "Is the opening strong enough?",
    "context": {
        "idea": {"title": "Why agents leak data", "note": "For managers."},
        "subjects": [{"name": "AI security", "covers": "Attacks and defences."}],
        "voice": "Short sentences. No hype.",
        "core_text": "Agents read what they are sent.",
    },
    "idea_id": 1,
    "model": "anthropic/claude-sonnet-5.5",
    "steps": 0,
}
RUN = {
    "fence": FENCE,
    "tools": list(tools.TOOLS),
    "model": "anthropic/claude-sonnet-5.5",
    "subjects": [{"id": 1, "name": "AI security", "covers": "Attacks and defences."}],
    "steps": 0,
}
# What each Model is told in six situations, as a digest of its messages. The digests were
# taken from the code of 23 November 2026, when the rules were still written in
# rudcon.chat.agent and rudcon.suggest.agent and the Evaluation measured them: the move into
# prompt files changed not one character.
#
# A digest that no longer fits means the instructions changed. If that was meant, put the
# new digest here and say so in the commit; the Evaluation's numbers then describe the
# instructions before it.
TOLD = [
    (chat_agent, "every Tool", CHAT, "183f630bd637e872"),
    (
        chat_agent,
        "a Council seat, Lessons, a selection, earlier messages, a Tool used",
        {
            **CHAT,
            "tools": ["knowledge_base", "archive"],
            "steps": 1,
            "outcomes": [FOUND],
            "speaker": {"name": "The Skeptic", "stance": "Doubts every claim until it is shown."},
            "lessons": ["Open with the reader's problem.", "No rhetorical questions."],
            "selection": "Agents read what they are sent.",
            "history": [
                {"role": "author", "text": "What is missing?"},
                {"role": "model", "text": "An example [P1]."},
            ],
        },
        "f1fd749a5810a666",
    ),
    (
        chat_agent,
        "the last step, no Tool left",
        {**CHAT, "steps": 5, "outcomes": [FOUND]},
        "495bb3b5d1e893a7",
    ),
    (suggest_agent, "web search ticked and owed", RUN, "5c43b09e13922eaf"),
    (
        suggest_agent,
        "no web search, Lessons, a Tool used",
        {
            **RUN,
            "tools": ["knowledge_base", "ideas"],
            "steps": 1,
            "outcomes": [FOUND],
            "lessons": ["Nothing about pricing."],
        },
        "791ec07258c525a4",
    ),
    (
        suggest_agent,
        "the last step, no Tool left",
        {**RUN, "steps": 7, "outcomes": [FOUND]},
        "2e4e3384243b6395",
    ),
]


@pytest.mark.parametrize(
    "agent, state, digest",
    [(agent, state, digest) for agent, _name, state, digest in TOLD],
    ids=[f"{agent.__name__.split('.')[1]}: {name}" for agent, name, _state, _digest in TOLD],
)
def test_the_models_are_told_what_they_were_told_when_they_were_measured(agent, state, digest):
    told = json.dumps(agent.messages(state), ensure_ascii=False)
    assert hashlib.sha256(told.encode("utf-8")).hexdigest()[:16] == digest


def test_the_rules_are_in_the_files_and_no_longer_in_the_code():
    chat = prompt_files.prompt("chat_system").template
    run = prompt_files.prompt("suggest_system").template
    assert "- You never change the Core text." in chat and chat.endswith("- $fence_rule\n")
    assert "- Do not invent facts, numbers or sources." in run and run.endswith("- $fence_rule\n")
    source = Path(rudcon.__file__).parent
    assert "You never change the Core text" not in (source / "chat/agent.py").read_text("utf-8")
    assert "Do not invent facts" not in (source / "suggest/agent.py").read_text("utf-8")
