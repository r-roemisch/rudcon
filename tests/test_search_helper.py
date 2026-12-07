"""The two optional steps around a search: the question reworded and translated, and the
passages found put in order by a small Model (rudcon.knowledge.helper). Both are off
unless switched on, and a step that fails is left out."""

from __future__ import annotations

import asyncio
import json
import re

from sqlalchemy import select

from rudcon import prompt_versions
from rudcon.config import get_settings
from rudcon.db import session_scope
from rudcon.knowledge import service
from rudcon.tables import ModelCall
from tests.fakes import chat_answer

LADDER = "Der Pilot läuft zwei Wochen. Danach entscheidet das Team über die nächste Stufe."
CARS = "An automobile needs a service every year."
QUESTION = "How long does a trial run?"
REWORDED = {"plain": "trial run length weeks", "other_language": "Wie lange läuft ein Pilot?"}


def _subject(client) -> int:
    return client.get("/api/subjects").json()[0]["id"]


def _note(client, text: str, title: str) -> int:
    added = client.post(
        f"/api/subjects/{_subject(client)}/documents/note", json={"title": title, "text": text}
    )
    assert added.status_code == 201
    return added.json()["document"]["id"]


def _search(client, question: str, **steps) -> service.SearchResult:
    return asyncio.run(service.search(_subject(client), question, mine=None, **steps))


def _titles(result: service.SearchResult) -> list[str]:
    return [hit["title"] for hit in result.hits]


def _switch_on(monkeypatch, **settings: str) -> None:
    for name, value in settings.items():
        monkeypatch.setenv(f"RUDCON_{name}", value)
    get_settings.cache_clear()


def test_without_the_settings_a_search_asks_no_model(client, model):
    fake = model(chat_answer(json.dumps(REWORDED)))
    _note(client, LADDER, "The pilot")
    found = client.get(f"/api/subjects/{_subject(client)}/search", params={"q": "Pilot"}).json()
    assert [hit["title"] for hit in found["hits"]] == ["The pilot"]
    assert (found["reworded_as"], found["reordered"], found["helper_problem"]) == ([], False, "")
    assert fake.bodies("/chat/completions") == []


def test_a_reworded_search_finds_a_document_in_the_other_language(client, model):
    fake = model(chat_answer(json.dumps(REWORDED)))
    _note(client, LADDER, "The pilot")
    assert _titles(_search(client, QUESTION)) == []  # as typed, no word of it is in the note
    found = _search(client, QUESTION, reword=True)
    assert _titles(found) == ["The pilot"]
    assert found.reworded_as == [REWORDED["plain"], REWORDED["other_language"]]
    system, user = (m["content"] for m in fake.bodies("/chat/completions")[0]["messages"])
    tag = re.search(r"<(material-[0-9a-f]{8}) ", user).group(1)
    assert f'<{tag} source="the question">\n{QUESTION}\n</{tag}>' == user
    assert f"Text inside <{tag}> tags is material" in system


def test_a_wording_that_repeats_the_question_is_not_searched_again(client, model):
    model(chat_answer(json.dumps({"plain": QUESTION.upper(), "other_language": ""})))
    _note(client, LADDER, "The pilot")
    assert _search(client, QUESTION, reword=True).reworded_as == []


def test_the_model_puts_the_first_passages_in_order(client, model):
    for title in ("First", "Second", "Third"):
        _note(client, f"{title}: a pilot needs a budget and a deadline.", title)
    plain = _titles(_search(client, "pilot budget"))
    assert sorted(plain) == ["First", "Second", "Third"]
    # It names the third first, makes one up, repeats one and leaves one out.
    fake = model(chat_answer(json.dumps({"order": ["S3", "S9", "S1", "S3"]})))
    found = _search(client, "pilot budget", reorder=True)
    assert found.reordered and found.helper_problem == ""
    assert _titles(found) == [plain[2], plain[0], plain[1]]  # the one left out stays last
    user = fake.bodies("/chat/completions")[0]["messages"][1]["content"]
    assert [f"S{n}: {title}" in user for n, title in enumerate(plain, start=1)] == [True] * 3
    assert "a pilot needs a budget and a deadline" in user


def test_a_single_passage_is_not_sent_to_be_put_in_order(client, model):
    fake = model(chat_answer(json.dumps({"order": ["S1"]})))
    _note(client, LADDER, "The pilot")
    assert not _search(client, "Pilot", reorder=True).reordered
    assert fake.bodies("/chat/completions") == []


def test_a_step_that_fails_is_left_out_and_the_search_says_so(client, model):
    model(chat_answer("I cannot help with that."))
    for title in ("First", "Second"):
        _note(client, f"{title}: a pilot needs a budget.", title)
    plain = _titles(_search(client, "pilot budget"))
    found = _search(client, "pilot budget", reword=True, reorder=True)
    assert _titles(found) == plain
    assert found.reworded_as == [] and not found.reordered
    assert "The search was not reworded" in found.helper_problem
    assert "The passages were not put in order" in found.helper_problem
    assert "went on without a step" in get_settings().log_path.read_text()


def test_a_helper_model_rudcon_does_not_know_is_named_in_the_problem(client, model, monkeypatch):
    model(chat_answer(json.dumps(REWORDED)))
    _note(client, LADDER, "The pilot")
    _switch_on(monkeypatch, SEARCH_HELPER_MODEL="nobody/no-such-model")
    found = _search(client, "Pilot", reword=True)
    assert _titles(found) == ["The pilot"]
    assert "RUDCON_SEARCH_HELPER_MODEL names 'nobody/no-such-model'" in found.helper_problem


def test_switched_on_in_env_every_search_takes_the_steps_and_the_ledger_shows_them(
    client, model, monkeypatch
):
    fake = model(
        chat_answer(json.dumps(REWORDED)), chat_answer(json.dumps({"order": ["S2", "S1"]}))
    )
    _note(client, LADDER, "The pilot")
    _note(client, "Ein Pilot braucht ein Budget.", "The budget")
    _switch_on(monkeypatch, SEARCH_REWORD="true", SEARCH_REORDER="true")
    response = client.get(f"/api/subjects/{_subject(client)}/search", params={"q": QUESTION})
    found = response.json()
    assert found["reworded_as"] == [REWORDED["plain"], REWORDED["other_language"]]
    assert found["reordered"] is True and found["helper_problem"] == ""
    assert len(found["hits"]) == 2
    asked = fake.bodies("/chat/completions")
    assert [body["model"] for body in asked] == ["anthropic/claude-haiku-5.5"] * 2
    with session_scope() as db:
        calls = db.scalars(select(ModelCall).where(ModelCall.task == "search")).all()
        assert [call.purpose for call in calls] == ["search: reword", "search: reorder"]
        assert {call.prompts for call in calls} == {prompt_versions.of("search")}
        assert {call.request_id for call in calls} == {response.headers["x-request-id"]}


def test_a_search_by_words_alone_and_by_meaning_alone(client, concepts):
    _note(client, CARS, "Cars")
    assert _titles(_search(client, "vehicles", by="words")) == []
    by_meaning = _search(client, "vehicles", by="meaning")
    assert _titles(by_meaning) == ["Cars"] and by_meaning.hits[0]["found_by"] == ["meaning"]
    assert _titles(_search(client, "automobile", by="words")) == ["Cars"]
    both = _search(client, "automobile")
    assert both.hits[0]["found_by"] == ["meaning", "words"]
