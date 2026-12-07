"""The Content Workshop: starting a Core text, saving it as it is written, finishing it, and
sending it to Channels."""

from __future__ import annotations

from fastapi.testclient import TestClient

from rudcon import db
from tests.conftest import BASE_URL


def _idea(client, title: str = "Explain the lethal trifecta") -> int:
    return client.post("/api/ideas", json={"title": title}).json()["id"]


def _start(client, idea: int) -> dict:
    response = client.post(f"/api/ideas/{idea}/core-text")
    assert response.status_code in (200, 201), response.text
    return response.json()


def _save(client, idea: int, text: str, base: int):
    return client.put(f"/api/ideas/{idea}/core-text", json={"text": text, "base_revision": base})


def _finished(client, text: str = "Any two are fine; all three leak data.") -> int:
    idea = _idea(client)
    _start(client, idea)
    _save(client, idea, text, 0)
    assert client.post(f"/api/ideas/{idea}/core-text/finish").status_code == 200
    return idea


def test_an_open_idea_goes_into_the_workshop_once(client):
    idea = _idea(client)
    first = client.post(f"/api/ideas/{idea}/core-text")
    assert first.status_code == 201
    detail = first.json()
    assert detail["core"] == {
        "text": "", "status": "in_work", "revision": 0, "words": 0,
        "updated_at": detail["core"]["updated_at"], "finished_at": None,
    }  # fmt: skip
    assert detail["idea"]["core_text"] == "in_work"
    assert [c["key"] for c in detail["channels"]] == ["website", "x", "youtube", "linkedin"]
    again = client.post(f"/api/ideas/{idea}/core-text")
    assert again.status_code == 200  # the same Core text, not a second one


def test_only_an_open_idea_can_go_into_the_workshop(client):
    idea = _idea(client)
    client.patch(f"/api/ideas/{idea}", json={"status": "closed"})
    response = client.post(f"/api/ideas/{idea}/core-text")
    assert response.status_code == 409
    assert "Reopen it first" in response.json()["error"]["message"]


def test_the_text_is_saved_revision_by_revision(client):
    idea = _idea(client)
    _start(client, idea)
    saved = _save(client, idea, "Three ingredients.", 0).json()
    assert saved["revision"] == 1 and saved["words"] == 2
    assert _save(client, idea, "Three ingredients.", 1).json()["revision"] == 1  # no change
    assert _save(client, idea, "Three ingredients, two are fine.", 1).json()["revision"] == 2
    assert client.get(f"/api/ideas/{idea}/core-text").json()["core"]["text"] == (
        "Three ingredients, two are fine."
    )


def test_a_save_based_on_an_old_revision_is_refused_not_lost(client):
    idea = _idea(client)
    _start(client, idea)
    _save(client, idea, "Written in the first window.", 0)
    late = _save(client, idea, "Written in a second window that loaded revision 0.", 0)
    assert late.status_code == 409
    assert late.json()["error"]["code"] == "conflict"
    assert "another window" in late.json()["error"]["message"]
    assert client.get(f"/api/ideas/{idea}/core-text").json()["core"]["text"] == (
        "Written in the first window."
    )


def test_the_text_survives_a_restart_in_the_middle_of_writing(app):
    with TestClient(app, base_url=BASE_URL) as client:
        idea = _idea(client)
        _start(client, idea)
        _save(client, idea, "Half a sentence, then the power went", 0)
    db.reset()  # the server stops; the database is closed

    from rudcon.app import create_app

    with TestClient(create_app(), base_url=BASE_URL) as client:
        core = client.get(f"/api/ideas/{idea}/core-text").json()["core"]
    assert core["text"] == "Half a sentence, then the power went"
    assert core["revision"] == 1


def test_an_empty_core_text_cannot_be_finished(client):
    idea = _idea(client)
    _start(client, idea)
    _save(client, idea, "   \n ", 0)
    response = client.post(f"/api/ideas/{idea}/core-text/finish")
    assert response.status_code == 409
    assert "Write the Core text first" in response.json()["error"]["message"]


def test_a_finished_core_text_can_still_be_changed(client):
    idea = _finished(client)
    detail = client.get(f"/api/ideas/{idea}/core-text").json()
    assert detail["core"]["status"] == "finished"
    assert detail["core"]["finished_at"]
    assert _save(client, idea, "A better ending.", detail["core"]["revision"]).status_code == 200
    assert client.get(f"/api/ideas/{idea}/core-text").json()["core"]["status"] == "finished"


def test_sending_to_channels_makes_one_piece_per_format(client):
    idea = _finished(client)
    response = client.post(
        f"/api/ideas/{idea}/pieces",
        json={"targets": [
            {"channel": "x", "format": "x_post"},
            {"channel": "x", "format": "x_post"},
            {"channel": "youtube", "format": "short"},
        ]},
    )  # fmt: skip
    assert response.status_code == 201
    pieces = response.json()["pieces"]
    assert [(p["channel_name"], p["format_name"]) for p in pieces] == [
        ("X", "X post"), ("X", "X post"), ("YouTube", "Short"),
    ]  # fmt: skip
    assert all(p["status"] == "draft" and not p["drafted"] for p in pieces)
    assert not any(p["older_than_core_text"] for p in pieces)


def test_the_formats_sent_last_time_come_ticked_next_time(client):
    first, second = _finished(client), _finished(client)
    assert client.get(f"/api/ideas/{first}/core-text").json()["last_sent"] == []
    targets = [{"channel": "x", "format": "x_post"}, {"channel": "x", "format": "x_post"},
               {"channel": "linkedin", "format": "linkedin_post"}]  # fmt: skip
    client.post(f"/api/ideas/{first}/pieces", json={"targets": targets})
    assert client.get(f"/api/ideas/{second}/core-text").json()["last_sent"] == [
        {"channel": "x", "format": "x_post"}, {"channel": "linkedin", "format": "linkedin_post"},
    ]  # fmt: skip


def test_an_idea_without_a_core_text_points_to_go_on_deciding(client):
    response = client.get(f"/api/ideas/{_idea(client)}/core-text")
    assert response.status_code == 404
    assert "Go: write the Core text" in response.json()["error"]["message"]


def test_a_core_text_in_work_cannot_be_sent(client):
    idea = _idea(client)
    _start(client, idea)
    _save(client, idea, "Not done yet.", 0)
    response = client.post(
        f"/api/ideas/{idea}/pieces", json={"targets": [{"channel": "x", "format": "x_post"}]}
    )
    assert response.status_code == 409
    assert "Finish the Core text" in response.json()["error"]["message"]


def test_a_format_that_does_not_exist_is_refused(client):
    idea = _finished(client)
    for target in ({"channel": "x", "format": "short"}, {"channel": "tiktok", "format": "clip"}):
        response = client.post(f"/api/ideas/{idea}/pieces", json={"targets": [target]})
        assert response.status_code == 422
    assert client.post(f"/api/ideas/{idea}/pieces", json={"targets": []}).status_code == 422


def test_a_piece_not_yet_drafted_is_never_older_than_the_core_text(client):
    """It will be drafted from the latest Core text. (Drafted Pieces: tests/test_pieces.py.)"""
    idea = _finished(client)
    detail = client.post(
        f"/api/ideas/{idea}/pieces",
        json={"targets": [{"channel": "linkedin", "format": "linkedin_post"}]},
    ).json()
    _save(client, idea, "Changed after the Piece was made.", detail["core"]["revision"])
    [piece] = client.get(f"/api/ideas/{idea}/core-text").json()["pieces"]
    assert piece["older_than_core_text"] is False


def test_a_draft_piece_sent_by_mistake_can_be_withdrawn(client):
    idea = _finished(client)
    detail = client.post(
        f"/api/ideas/{idea}/pieces", json={"targets": [{"channel": "website",
                                                         "format": "blog_post"}]}
    ).json()  # fmt: skip
    piece = detail["pieces"][0]["id"]
    assert client.delete(f"/api/pieces/{piece}").status_code == 204
    assert client.get(f"/api/ideas/{idea}/core-text").json()["pieces"] == []
    assert client.delete(f"/api/pieces/{piece}").status_code == 404


def test_an_idea_with_a_core_text_is_closed_not_discarded(client):
    idea = _idea(client)
    _start(client, idea)
    refused = client.patch(f"/api/ideas/{idea}", json={"status": "discarded"})
    assert refused.status_code == 409
    assert "Close it instead" in refused.json()["error"]["message"]
    assert client.patch(f"/api/ideas/{idea}", json={"status": "closed"}).status_code == 200


def test_the_workshop_lists_open_ideas_with_a_core_text(client):
    writing, done, closed, plain = (
        _idea(client, t) for t in ("Writing", "Done", "Closed", "Plain")
    )
    for idea in (writing, done, closed):
        _start(client, idea)
    _save(client, writing, "Some words here.", 0)
    _save(client, done, "Finished words.", 0)
    client.post(f"/api/ideas/{done}/core-text/finish")
    client.patch(f"/api/ideas/{closed}", json={"status": "closed"})
    listed = client.get("/api/workshop").json()
    assert {row["title"]: row["status"] for row in listed} == {
        "Writing": "in_work",
        "Done": "finished",
    }
    assert next(row for row in listed if row["title"] == "Writing")["words"] == 3
    ideas = {i["title"]: i["core_text"] for i in client.get("/api/ideas").json()["ideas"]}
    assert ideas == {"Writing": "in_work", "Done": "finished", "Plain": None}


def test_a_change_is_stored_before_its_answer_arrives(client):
    """Each save answers with the new revision; the very next save, sent at once with it,
    must find that revision stored. (A commit after the answer would let it read the old.)"""
    idea = _idea(client)
    _start(client, idea)
    revision = 0
    for n in range(40):
        response = _save(client, idea, f"Version {n}", revision)
        assert response.status_code == 200, (n, response.json())
        revision = response.json()["revision"]
    finished = client.post(f"/api/ideas/{idea}/core-text/finish")
    assert finished.status_code == 200
    assert client.get(f"/api/ideas/{idea}/core-text").json()["core"]["status"] == "finished"
