"""Subjects: added, renamed and removed in Settings."""

from __future__ import annotations


def _subjects(client) -> dict[str, dict]:
    return {subject["name"]: subject for subject in client.get("/api/subjects").json()}


def test_the_three_subjects_are_listed_with_their_descriptions(client):
    subjects = client.get("/api/subjects").json()
    assert [s["name"] for s in subjects] == [
        "AI implementation for non-technical people",
        "AI security",
        "AI development",
    ]
    assert all(s["description"] and s["documents"] == 0 for s in subjects)


def test_a_subject_can_be_added_renamed_and_described(client):
    added = client.post("/api/subjects", json={"name": "  Content   strategy ", "description": ""})
    assert added.status_code == 201
    subject = added.json()
    assert subject["name"] == "Content strategy"

    changed = client.patch(
        f"/api/subjects/{subject['id']}",
        json={"name": "Creator economy", "description": "How creators earn a living."},
    )
    assert changed.status_code == 200
    assert changed.json()["name"] == "Creator economy"
    assert _subjects(client)["Creator economy"]["description"] == "How creators earn a living."


def test_two_subjects_cannot_share_a_name(client):
    response = client.post("/api/subjects", json={"name": "ai SECURITY"})
    assert response.status_code == 409
    assert "already a Subject called “AI security”" in response.json()["error"]["message"]

    development = _subjects(client)["AI development"]["id"]
    response = client.patch(f"/api/subjects/{development}", json={"name": "AI security"})
    assert response.status_code == 409


def test_a_subject_needs_a_name(client):
    response = client.post("/api/subjects", json={"name": "   "})
    assert response.status_code == 422
    assert response.json()["error"]["message"] == "Give the Subject a name."


def test_an_empty_subject_can_be_removed(client):
    subject = _subjects(client)["AI development"]["id"]
    assert client.delete(f"/api/subjects/{subject}").status_code == 204
    assert "AI development" not in _subjects(client)


def test_a_subject_with_documents_cannot_be_removed(client):
    subject = _subjects(client)["AI security"]["id"]
    client.post(
        f"/api/subjects/{subject}/documents/note",
        json={"title": "A note", "text": "Prompt injection hides instructions in content."},
    )
    response = client.delete(f"/api/subjects/{subject}")
    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "subject_in_use"
    assert "still has 1 document" in error["message"]
    assert _subjects(client)["AI security"]["documents"] == 1


def test_a_subject_that_does_not_exist_is_reported_plainly(client):
    response = client.delete("/api/subjects/999")
    assert response.status_code == 404
    assert "does not exist" in response.json()["error"]["message"]
