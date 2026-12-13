"""Drafting reads its instructions with rudcon.prompt_files.prompt, wherever the code that
asks the Model lives: an improved version put in a file's place for one Evaluation run
(evals.variants.adapt_prompt) is what the Model is given and what the version of the
instructions is taken from, and the shipped one is back when the run is over."""

from __future__ import annotations

import json
import re
from contextlib import ExitStack

from evals import variants
from rudcon import pieces, prompt_files, prompt_versions
from rudcon.channels import find_format
from tests.fakes import adapter, chat_answer
from tests.test_pieces import _change_core, _drafted, _options

# A sentence that only evals/prompts/adapt_system.improved.txt has.
ONLY_IMPROVED = "Facts come only from the Core text."


def _system() -> str:
    channel, fmt = find_format("x", "x_post")
    return pieces.messages(
        channel, fmt, idea_title="A title", core_text="A Core text.", voice="", rules=""
    )[0]["content"]


def test_the_drafting_messages_carry_the_improved_instructions_while_they_are_in_place():
    assert ONLY_IMPROVED in variants.improved("adapt_system").template
    assert ONLY_IMPROVED not in _system()
    with variants.adapt_prompt("improved"):
        assert ONLY_IMPROVED in _system()
    assert ONLY_IMPROVED not in _system()


def test_the_version_of_the_drafting_instructions_follows_the_ones_in_place():
    shipped = prompt_versions.of("adapt")
    with variants.adapt_prompt("improved"):
        improved = prompt_versions.of("adapt")
    assert re.fullmatch(r"[0-9a-f]{12}", improved) and improved != shipped
    assert prompt_versions.of("adapt") == shipped


def test_a_draft_and_a_part_rewritten_are_asked_for_with_the_instructions_in_place(client, model):
    fake = model()
    with variants.adapt_prompt("improved"):
        piece = _drafted(client, "x", "x_post")
        assert _options(client, piece, "text").status_code == 200
    redraft = client.post(f"/api/pieces/{piece['id']}/draft", json={"note": "Shorter."})
    assert redraft.status_code == 200, redraft.text
    systems = [body["messages"][0]["content"] for body in fake.bodies("/chat/completions")]
    assert [ONLY_IMPROVED in system for system in systems] == [True, True, False]
    # Each version of the draft records the instructions it was written with.
    first, second = redraft.json()["versions"]["list"]
    assert first["prompts"] != second["prompts"] == prompt_versions.of("adapt")


MARK = "(read with rudcon.prompt_files: {})"


def _marks(text: str) -> set[str]:
    return set(re.findall(re.escape(MARK).replace(r"\{\}", r"(\w+)"), text))


ADAPT_FILES = sorted(p.stem for p in prompt_files.PROMPTS.glob("adapt_*.txt"))


def test_every_prompt_file_for_drafting_is_read_with_the_one_loader(client, model):
    with ExitStack() as marked:  # every drafting file, with its name added at its end
        for name in ADAPT_FILES:
            text = prompt_files.prompt(name).template + "\n" + MARK.format(name)
            marked.enter_context(prompt_files.in_place_of(name, text))
        _draft_every_way_and_check_the_files_read(client, model)


def _draft_every_way_and_check_the_files_read(client, model) -> None:
    too_long = chat_answer(json.dumps({"text": "x" * 300}))
    fake = model(
        chat_answer("Not JSON."), adapter,  # a draft, repaired
        too_long, adapter,  # a redraft, shortened
        adapter,  # the Core text's changes brought in
        chat_answer("Not JSON."), adapter,  # one part rewritten, repaired
        adapter,  # selected words rewritten
    )  # fmt: skip
    piece = _drafted(client, "x", "x_post")
    url = f"/api/pieces/{piece['id']}"
    assert client.post(f"{url}/draft", json={"note": "Shorter."}).status_code == 200
    _change_core(client, piece, "A changed Core text.")
    assert client.post(f"{url}/draft", json={"update": True}).status_code == 200
    assert _options(client, piece, "text").status_code == 200
    selection = {"part": "text", "start": 0, "end": 5, "how": "sharper"}
    assert client.post(f"{url}/selection-options", json=selection).status_code == 200

    asked = [
        _marks("\n".join(message["content"] for message in body["messages"]))
        for body in fake.bodies("/chat/completions")
    ]
    always = {"adapt_system", "adapt_core"}
    assert all(always <= files for files in asked)
    assert [files - always for files in asked] == [
        set(), {"adapt_repair"},
        {"adapt_redraft"}, {"adapt_redraft", "adapt_shorten"},
        {"adapt_update"},
        {"adapt_part"}, {"adapt_part", "adapt_repair"},
        {"adapt_selection"},
    ]  # fmt: skip
    # The version of the instructions is taken from the same files, read the same way.
    [files_of_the_version] = prompt_versions.SOURCES["adapt"]
    assert _marks("\n".join(files_of_the_version())) == set().union(*asked)
