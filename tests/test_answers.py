"""What a Model answers is read in one place, rudcon.answers, one typed shape per task:
what is taken, what is repaired and what is refused is the same rule for every shape."""

from __future__ import annotations

import json
import re
from pathlib import Path

import httpx2 as httpx
import pytest

import rudcon
from rudcon import answers
from rudcon.answers import (
    ChatAnswer,
    ChatStep,
    CouncilSummary,
    DoneSummary,
    Lessons,
    LevelOpinion,
    PartOptions,
    PercentOpinion,
    Reordered,
    Reworded,
    Suggestions,
    ToolUse,
    Variants,
)
from tests.fakes import chat_answer
from tests.test_chat import _send, scripted  # noqa: F401  (a fixture)
from tests.test_lessons import _drafted
from tests.test_suggest import SUGGESTION, _start, run  # noqa: F401  (a fixture)

# ── Reading the text ──────────────────────────────────────────────────────────────────


def test_an_answer_is_read_out_of_a_code_fence_and_what_else_it_holds_is_ignored():
    text = '```json\n{"summary": "Done twice, in 2024.", "confidence": 0.9}\n```'
    assert DoneSummary.read(text).summary == "Done twice, in 2024."
    # An object inside a list is still the object.
    assert DoneSummary.read('[{"summary": "Done."}]').summary == "Done."


@pytest.mark.parametrize(
    "text, problem",
    [
        ("Done twice.", "there is no JSON object in it"),
        ('{"summary": "Done twice', "there is no JSON object in it"),
        ('{"summary": Done}', "its JSON does not parse (Expecting value)"),
    ],
)
def test_a_text_that_holds_no_json_object_is_refused_with_the_reason(text, problem):
    with pytest.raises(ValueError) as refused:
        DoneSummary.read(text)
    assert str(refused.value) == problem


# ── A text is a text ──────────────────────────────────────────────────────────────────


def test_a_number_where_a_text_belongs_is_taken_as_that_text():
    [variant] = Variants.of({"variants": [{"title": 2026, "note": 3.5}]}).variants
    assert (variant.title, variant.note, variant.reason) == ("2026", "3.5", "")


@pytest.mark.parametrize("title", [["a", "b"], {"en": "A title"}, True, None, "", "  ", 0])
def test_anything_else_where_a_text_belongs_counts_as_missing(title):
    # Before the shapes a list was written out as text: a Suggestion titled "['a', 'b']".
    good = {"title": "A title"}
    assert [v.title for v in Variants.of({"variants": [{"title": title}, good]}).variants] == [
        "A title"
    ]
    assert Reworded.of({"plain": title, "other_language": "eine Frage"}).plain == ""


def test_texts_are_cut_to_their_lengths_and_lines_are_put_on_one_line():
    long = {"title": " t" + "x" * 400, "note": "n" * 4000, "reason": "r" * 600}
    [variant] = Variants.of({"variants": [long]}).variants
    assert (len(variant.title), len(variant.note), len(variant.reason)) == (300, 3000, 500)
    assert variant.title.startswith("tx")
    assert DoneSummary.of({"summary": " Done\n\ntwice,\tin 2024. "}).summary == (
        "Done twice, in 2024."
    )
    assert len(DoneSummary.of({"summary": "word " * 400}).summary) == 1200


# ── A list is a list ──────────────────────────────────────────────────────────────────


def test_one_line_of_text_where_a_list_belongs_is_one_entry_not_its_letters():
    summary = CouncilSummary.of({"agreements": "They agree the opening drags."})
    assert summary.agreements == ["They agree the opening drags."]
    assert ChatAnswer.of({"answer": "Yes.", "used": "P1"}).used == ["P1"]
    suggestion = {"title": "A title", "rests_on": "P2"}
    assert Suggestions.of({"suggestions": [suggestion]}).suggestions[0].rests_on == ["P2"]
    # Read as a list, "12" was items 1 and 2.
    lesson = {"place": "chat", "text": "Shorter.", "rests_on": "12"}
    assert Lessons.of({"lessons": [lesson]}).lessons[0].rests_on == [12]


@pytest.mark.parametrize("value", [5, 0.5, True, None, {"P1": "because"}])
def test_anything_else_where_a_list_belongs_is_an_empty_list(value):
    # Before the shapes a number there ended the turn with a failure nobody foresaw, and
    # an object was read as the list of its keys.
    read = ChatAnswer.of({"answer": "Yes.", "insert": value, "used": value})
    assert (read.answer, read.insert, read.used) == ("Yes.", [], [])
    assert Suggestions.of({"suggestions": value}).suggestions == []
    assert Lessons.of({"lessons": value}).lessons == []
    summary = CouncilSummary.of({"agreements": value, "proposals": value})
    assert (summary.agreements, summary.proposals) == ([], [])


def test_an_entry_that_does_not_fit_is_left_out_and_the_others_are_kept():
    read = Suggestions.of(
        {
            "suggestions": [
                {"note": "No title."},
                "a line of text",
                None,
                {"title": "Kept", "rests_on": ["P1", 7, None, " idea 14 "], "subject": 3},
            ]
        }
    )
    [kept] = read.suggestions
    assert (kept.title, kept.rests_on, kept.subject) == ("Kept", ["P1", "idea 14"], "3")
    answer = ChatAnswer.of(
        {
            "answer": "Yes [P1].",
            "insert": [
                {"label": "No text"},
                {"text": "  "},
                {"text": 5},
                {"text": " A passage. "},
                {"label": 7, "text": "Another."},
            ],
            "used": ["P1", 2, None, ["P3"], True],
        }
    )
    assert [(p.label, p.text) for p in answer.insert] == [
        ("A passage", " A passage. "),
        ("7", "Another."),
    ]
    assert answer.used == ["P1", "2"]


def test_lists_are_cut_to_their_lengths_after_what_does_not_fit_is_left_out():
    passages = [{"text": ""}, *({"text": f"Passage {n}."} for n in range(1, 8))]
    assert [p.text for p in ChatAnswer.of({"insert": passages}).insert] == [
        f"Passage {n}." for n in range(1, 6)
    ]
    points = ["", None, *(f"Point {n}" for n in range(1, 11))]
    summary = CouncilSummary.of({"agreements": points, "proposals": passages})
    assert summary.agreements == [f"Point {n}" for n in range(1, 9)]
    assert len(summary.proposals) == 5


def test_the_items_a_lesson_rests_on_are_whole_numbers_also_written_as_text():
    lesson = {"rests_on": [3, "4", " 5", "x", "²", -1, 2.0, True, None, "12345678901", 10**30]}
    assert Lessons.of({"lessons": [lesson]}).lessons[0].rests_on == [3, 4, 10**30]


# ── An answer is refused only when nothing usable is left ─────────────────────────────


def test_the_chats_step_needs_an_answer_or_a_tool_and_takes_either():
    assert ChatStep.of({"answer": "Shorter."}).answer == "Shorter."
    assert ChatStep.of({"use": "ideas", "input": {}}).use == "ideas"
    for neither in ({}, {"answer": "  "}, {"answer": 42}, {"use": ["ideas"]}, {"text": "Hi."}):
        with pytest.raises(ValueError) as refused:
            ChatStep.of(neither)
        assert str(refused.value) == 'it has neither an "answer" nor a Tool to "use"'


def test_a_tool_is_named_by_whatever_was_written_and_its_input_is_an_object_or_none():
    assert ToolUse.of({"use": "ideas", "input": {"query": "x"}}).input == {"query": "x"}
    # The Model is then told that no Tool of that name is available, as before.
    assert [ToolUse.of(a).use for a in ({}, {"use": None}, {"use": 7})] == ["None", "None", "7"]
    assert [ToolUse.of({"use": "ideas", "input": i}).input for i in (None, "x", ["a"])] == [{}] * 3


def test_sharpen_and_the_done_check_are_refused_with_nothing_usable():
    for nothing in ({}, {"variants": []}, {"variants": [{"note": "No title."}]}):
        with pytest.raises(ValueError, match="^no variants$"):
            Variants.of(nothing)
    for nothing in ({}, {"summary": "  "}, {"summary": ["Done", "twice"]}):
        with pytest.raises(ValueError, match="^no summary$"):
            DoneSummary.of(nothing)


def test_the_second_opinion_needs_its_reason_and_a_number_in_range_or_none():
    read = PercentOpinion.of({"reason": " Reads plainly. ", "percent": 12.6})
    assert (read.reason, read.percent) == ("Reads plainly.", 13)
    assert PercentOpinion.of({"reason": "Too short to say.", "percent": None}).percent is None
    assert LevelOpinion.of({"reason": "Clear.", "level": 4}).level == 4
    assert LevelOpinion.of({"reason": "Too short to say."}).level is None
    refused = [
        (PercentOpinion, {"percent": 40}, '"reason" is missing'),
        (PercentOpinion, {"reason": "  ", "percent": 400}, '"reason" is missing'),
        (PercentOpinion, {"reason": "Clear.", "percent": 101}, "not a number from 0 to 100"),
        (PercentOpinion, {"reason": "Clear.", "percent": "40"}, "not a number from 0 to 100"),
        (LevelOpinion, {"reason": "Clear.", "level": 0}, '"level" is not a level from 1 to 5'),
        (LevelOpinion, {"reason": "Clear.", "level": [3]}, '"level" is not a level from 1 to 5'),
    ]
    for shape, answer, problem in refused:
        with pytest.raises(ValueError, match=problem):
            shape.of(answer)


def test_two_shapes_must_be_the_lists_they_were_asked_as():
    assert Reordered.of({"order": ["S2", 3, None, " s1 "]}).order == ["S2", " s1 "]
    for no_list in ({}, {"order": "S1"}, {"order": {"S1": 1}}):
        with pytest.raises(ValueError, match="^it gave no order$"):
            Reordered.of(no_list)
    assert PartOptions.of({"options": [" One. ", "Two."]}).options == ["One.", "Two."]
    for no_list in ({}, {"options": "One."}, {"options": ["One.", 2]}):
        with pytest.raises(ValueError, match='^"options" is not a list of strings$'):
            PartOptions.of(no_list)


# ── In Rudcon ─────────────────────────────────────────────────────────────────────────


def test_an_answer_whose_lists_are_not_lists_is_still_the_chats_answer(client, scripted):  # noqa: F811
    subject = client.get("/api/subjects").json()[0]["id"]
    client.post(
        f"/api/subjects/{subject}/documents/note",
        json={"title": "Field notes", "text": "Web pages can carry hidden instructions."},
    )
    scripted(
        {"use": "knowledge_base", "input": {"query": "hidden instructions"}},
        # One source named as text, and a number where the passages to insert belong.
        {"answer": "Pages can carry instructions.", "used": "P1", "insert": 5},
    )
    idea = client.post("/api/ideas", json={"title": "Agents", "subject_id": subject}).json()["id"]
    answer = _send(client, idea, "What do my notes say?").json()["messages"][1]
    assert (answer["status"], answer["text"]) == ("done", "Pages can carry instructions.")
    assert [s["id"] for s in answer["sources"]] == ["P1"] and answer["inserts"] == []


def test_a_run_keeps_the_suggestions_that_have_a_title(client, run):  # noqa: F811
    run({"suggestions": [{"title": ["no", "title"]}, {"note": "None either."}, SUGGESTION, 7]})
    body = _start(client, tools=[]).json()
    assert body["run"]["status"] == "done"
    assert [s["title"] for s in body["suggestions"]] == [SUGGESTION["title"]]


def test_a_run_whose_suggestions_are_no_list_fails_with_what_to_do(client, run):  # noqa: F811
    run({"suggestions": 5})
    body = _start(client, tools=[]).json()
    assert body["run"]["status"] == "failed"
    assert "wrote no usable Suggestions" in body["run"]["error"]


def test_a_lesson_resting_on_one_item_written_as_text_rests_on_that_item(client, model):
    fake = model()
    piece = _drafted(client)
    for note in ("Shorter.", "Open with the result.", "Less hype."):
        client.post(f"/api/pieces/{piece['id']}/draft", json={"note": note})

    def reviewer(request: httpx.Request) -> httpx.Response:
        content = json.loads(request.content)["messages"][1]["content"]
        ids = [int(i) for i in re.findall(r"^\[(\d+)\]", content, re.M)]
        lessons = [
            {"place": "x", "text": "Lead with the result.", "rests_on": [str(i) for i in ids]},
            # One item, written as text: not enough to rest a Lesson on, and not its digits.
            {"place": "x", "text": "Too thin to stand.", "rests_on": "123"},
            {"place": ["x"], "text": "No place.", "rests_on": ids},
        ]
        return chat_answer(json.dumps({"lessons": lessons}))

    fake.answers["/v1/chat/completions"] = [reviewer]
    [proposed] = client.post("/api/lessons/review").json()["lessons"]
    assert proposed["text"] == "Lead with the result." and len(proposed["rests_on"]) == 3


def test_a_models_answer_is_read_with_the_shapes_and_nowhere_else():
    source = Path(rudcon.__file__).parent
    reads = {
        str(path.relative_to(source))
        for path in source.rglob("*.py")
        if re.search(r"\bjson_object\(", path.read_text("utf-8"))
    }
    # Besides the shapes: the draft of a Piece, whose shape is its Format's, and the two
    # agents, whose step stays the object it was written as (it is kept with the run).
    assert reads == {"answers.py", "adapting.py", "chat/agent.py", "suggest/agent.py"}
    assert answers.json_object is rudcon.pieces.json_object
