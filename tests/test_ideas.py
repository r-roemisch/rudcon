"""Ideas: capturing, listing, changing, deciding on, closing, discarding and deleting."""

from __future__ import annotations

import pytest


def _capture(client, title: str, **extra):
    return client.post("/api/ideas", json={"title": title, **extra})


def _list(client, status: str = "open", **params) -> dict:
    response = client.get("/api/ideas", params={"status": status, **params})
    assert response.status_code == 200
    return response.json()


def _subject(client, name: str = "AI security") -> int:
    return next(s["id"] for s in client.get("/api/subjects").json() if s["name"] == name)


def test_an_idea_is_captured_from_one_line(client):
    response = _capture(client, "  Why agents need a  rule of two  ")
    assert response.status_code == 201
    idea = response.json()
    assert idea["title"] == "Why agents need a rule of two"
    assert idea["status"] == "open"
    assert idea["note"] == "" and idea["links"] == [] and idea["subject_id"] is None
    assert [i["title"] for i in _list(client)["ideas"]] == ["Why agents need a rule of two"]


def test_a_web_address_in_the_line_becomes_a_link(client):
    idea = _capture(
        client, "OWASP moved excessive agency up https://genai.owasp.org/llm-top-10/, worth a post"
    ).json()
    assert idea["title"] == "OWASP moved excessive agency up, worth a post"
    assert idea["links"] == [{"url": "https://genai.owasp.org/llm-top-10/", "title": ""}]


def test_an_idea_needs_words(client):
    for title in ("", "   ", "https://example.com/only-a-link"):
        response = _capture(client, title)
        assert response.status_code == 422
        assert response.json()["error"]["message"] == "Write a few words for the Idea."


def test_a_long_line_is_refused_with_a_way_out(client):
    response = _capture(client, "word " * 80)
    assert response.status_code == 422
    assert "put the rest in its note" in response.json()["error"]["message"]


def test_an_idea_can_carry_a_subject_a_note_and_links(client):
    subject = _subject(client)
    idea = _capture(
        client,
        "Prompt injection explained for managers",
        subject_id=subject,
        note="Start from the lethal trifecta.",
        links=[{"url": "https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/",
                "title": "The lethal trifecta"}],
    ).json()  # fmt: skip
    assert idea["subject_id"] == subject
    assert idea["note"] == "Start from the lethal trifecta."
    assert idea["links"][0]["title"] == "The lethal trifecta"


def test_ideas_can_be_listed_by_subject(client):
    security, development = _subject(client), _subject(client, "AI development")
    _capture(client, "One for security", subject_id=security)
    _capture(client, "One for development", subject_id=development)
    _capture(client, "One without a subject")
    listed = _list(client, subject_id=security)
    assert [i["title"] for i in listed["ideas"]] == ["One for security"]
    assert listed["counts"]["open"] == 1
    assert _list(client)["counts"]["open"] == 3


def test_an_idea_can_be_changed(client):
    idea = _capture(client, "First thought").json()
    subject = _subject(client)
    changed = client.patch(
        f"/api/ideas/{idea['id']}",
        json={
            "title": "A better thought",
            "note": "More detail.",
            "subject_id": subject,
            "links": [{"url": "https://example.org/a"}, {"url": "https://example.org/a"}],
        },
    ).json()
    assert changed["title"] == "A better thought"
    assert changed["note"] == "More detail."
    assert changed["subject_id"] == subject
    assert changed["links"] == [{"url": "https://example.org/a", "title": ""}]  # no duplicates

    cleared = client.patch(f"/api/ideas/{idea['id']}", json={"subject_id": None}).json()
    assert cleared["subject_id"] is None
    assert cleared["title"] == "A better thought"  # what was not sent stays


@pytest.mark.parametrize(
    ("links", "says"),
    [
        ([{"url": "ftp://example.org/x"}], "is not a web address"),
        ([{"url": "javascript:alert(1)"}], "is not a web address"),
        ([{"url": f"https://example.org/{n}"} for n in range(11)], "up to 10 links"),
    ],
)
def test_links_must_be_web_addresses_and_few(client, links, says):
    response = _capture(client, "An idea", links=links)
    assert response.status_code == 422
    assert says in response.json()["error"]["message"]


def test_an_unknown_subject_is_refused(client):
    response = _capture(client, "An idea", subject_id=999)
    assert response.status_code == 422
    assert "Subject does not exist" in response.json()["error"]["message"]


def test_closing_reopening_discarding_and_restoring(client):
    idea = _capture(client, "A thought").json()
    path = f"/api/ideas/{idea['id']}"

    assert client.patch(path, json={"status": "closed"}).json()["status"] == "closed"
    assert _list(client)["ideas"] == []
    assert [i["id"] for i in _list(client, "closed")["ideas"]] == [idea["id"]]

    refused = client.patch(path, json={"status": "discarded"})
    assert refused.status_code == 409
    assert "Reopen it first" in refused.json()["error"]["message"]

    assert client.patch(path, json={"status": "open"}).json()["status"] == "open"
    assert client.patch(path, json={"status": "discarded"}).json()["status"] == "discarded"
    counts = _list(client)["counts"]
    assert counts == {"open": 0, "closed": 0, "discarded": 1, "new": 0, "deciding": 0}
    assert client.patch(path, json={"status": "open"}).json()["status"] == "open"


def test_only_a_discarded_idea_can_be_deleted_for_good(client):
    idea = _capture(client, "A thought").json()
    path = f"/api/ideas/{idea['id']}"
    refused = client.delete(path)
    assert refused.status_code == 409
    assert "Discard it first" in refused.json()["error"]["message"]

    client.patch(path, json={"status": "discarded"})
    assert client.delete(path).status_code == 204
    assert client.patch(path, json={"title": "Back?"}).status_code == 404


def test_removing_a_subject_keeps_its_ideas(client):
    added = client.post("/api/subjects", json={"name": "Creator economy"}).json()
    idea = _capture(client, "Sponsorship rates", subject_id=added["id"]).json()
    assert client.delete(f"/api/subjects/{added['id']}").status_code == 204
    [kept] = _list(client)["ideas"]
    assert kept["id"] == idea["id"]
    assert kept["subject_id"] is None


def test_a_status_that_does_not_exist_is_refused(client):
    assert client.get("/api/ideas", params={"status": "maybe"}).status_code == 422
    idea = _capture(client, "A thought").json()
    assert client.patch(f"/api/ideas/{idea['id']}", json={"status": "maybe"}).status_code == 422


# ── Ideas and Deciding ────────────────────────────────────────────────────────────────


def _stage(client, stage: str) -> list[str]:
    return [i["title"] for i in _list(client, stage=stage)["ideas"]]


def test_decide_on_this_moves_an_idea_to_deciding_and_later_brings_it_back(client):
    first = _capture(client, "First").json()["id"]
    _capture(client, "Second")
    moved = client.post(f"/api/ideas/{first}/decide").json()
    assert moved["deciding_since"] and moved["judged"] is False
    assert _stage(client, "new") == ["Second"] and _stage(client, "deciding") == ["First"]
    counts = _list(client, stage="new")["counts"]
    assert counts["new"] == 1 and counts["deciding"] == 1 and counts["open"] == 2
    assert client.get(f"/api/ideas/{first}").json()["deciding_since"] == moved["deciding_since"]

    back = client.post(f"/api/ideas/{first}/later").json()
    assert back["deciding_since"] is None and back["status"] == "open"
    assert sorted(_stage(client, "new")) == ["First", "Second"]
    assert _stage(client, "deciding") == []


def test_deciding_lists_the_idea_there_longest_first(client):
    for title in ("Older", "Newer"):
        idea = _capture(client, title).json()["id"]
        client.post(f"/api/ideas/{idea}/decide")
    assert _stage(client, "deciding") == ["Older", "Newer"]
    assert client.get("/api/ideas", params={"stage": "nowhere"}).status_code == 422


def test_go_takes_an_idea_from_deciding_into_the_workshop(client):
    idea = _capture(client, "Worth it").json()["id"]
    client.post(f"/api/ideas/{idea}/decide")
    assert client.post(f"/api/ideas/{idea}/core-text").status_code == 201
    assert _stage(client, "deciding") == [] and _stage(client, "new") == []
    assert client.get(f"/api/ideas/{idea}").json()["deciding_since"] is None
    refused = client.post(f"/api/ideas/{idea}/decide")
    assert refused.status_code == 409 and "Content Workshop" in refused.json()["error"]["message"]


def test_drop_discards_an_idea_and_keeps_its_reason_as_feedback(client):
    from tests.test_feedback import _all

    idea = _capture(client, "A time waste").json()["id"]
    client.post(f"/api/ideas/{idea}/decide")
    dropped = client.post(f"/api/ideas/{idea}/drop", json={"reason": "  Done to death. "}).json()
    assert dropped["status"] == "discarded" and dropped["deciding_since"] is None
    [kept] = _all("drop")
    assert kept["target"] == "idea" and kept["place"] == "suggest"
    assert kept["value"]["reason"] == "Done to death." and kept["value"]["suggested"] is False
    assert client.post(f"/api/ideas/{idea}/drop", json={}).status_code == 409

    # Restored, it goes back to Ideas; dropped without a reason, it leaves no Feedback.
    client.patch(f"/api/ideas/{idea}", json={"status": "open"})
    assert _stage(client, "new") == ["A time waste"]
    client.post(f"/api/ideas/{idea}/drop", json={"reason": ""})
    assert len(_all("drop")) == 1


def test_discarding_or_closing_an_idea_takes_it_off_deciding(client):
    idea = _capture(client, "Gone").json()["id"]
    client.post(f"/api/ideas/{idea}/decide")
    client.patch(f"/api/ideas/{idea}", json={"status": "discarded"})
    client.patch(f"/api/ideas/{idea}", json={"status": "open"})
    assert _stage(client, "new") == ["Gone"]
    closed = client.post(f"/api/ideas/{idea}/decide")
    assert closed.status_code == 200
    client.patch(f"/api/ideas/{idea}", json={"status": "closed"})
    assert client.post(f"/api/ideas/{idea}/later").status_code == 409
    assert client.get(f"/api/ideas/{idea}").json()["deciding_since"] is None
