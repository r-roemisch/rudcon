"""The Archive: published Pieces grouped by Idea with their Core text, and the Archive's
texts in every Subject's search. Models are faked."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from rudcon.db import session_scope
from rudcon.knowledge import index
from rudcon.tables import Passage
from tests.fakes import DRAFTS
from tests.test_pieces import CORE, _finished, _sent


def _published(client, channel: str, fmt: str, url: str, *, idea: int | None = None,
               text: str | None = None) -> dict:  # fmt: skip
    """A Piece drafted, approved and marked published."""
    idea = idea if idea is not None else _finished(client)
    piece = _sent(client, idea, (channel, fmt))[-1]
    drafted = client.post(f"/api/pieces/{piece['id']}/draft", json={}).json()
    if text is not None:
        body = {"fields": {"text": text}, "base_revision": drafted["revision"]}
        client.put(f"/api/pieces/{piece['id']}", json=body)
    assert client.post(f"/api/pieces/{piece['id']}/approve").status_code == 200
    response = client.post(f"/api/pieces/{piece['id']}/publish", json={"url": url})
    assert response.status_code == 200, response.text
    return response.json()


def _passages(kind: str, source_id: int) -> list[Passage]:
    with session_scope() as db:
        rows = db.scalars(
            select(Passage)
            .where(Passage.source_kind == kind, Passage.source_id == source_id)
            .order_by(Passage.ordinal)
        ).all()
        db.expunge_all()
        return list(rows)


def _search(client, q: str, whose: str = "all") -> dict:
    subject = client.get("/api/subjects").json()[0]["id"]
    return client.get(f"/api/subjects/{subject}/search", params={"q": q, "whose": whose}).json()


# ── The Archive page ──────────────────────────────────────────────────────────────────


def test_a_published_piece_is_in_the_archive_with_its_core_text(client, model):
    model()
    idea = _finished(client)
    first = _published(client, "x", "x_post", "https://x.com/me/status/1", idea=idea)
    second = _published(client, "linkedin", "linkedin_post", "https://www.linkedin.com/posts/a",
                        idea=idea)  # fmt: skip
    other = _published(client, "x", "x_post", "https://x.com/me/status/2")
    unpublished = _sent(client, idea, ("youtube", "short"))[-1]

    page = client.get("/api/archive").json()
    assert page["counts"] == {"all": 3, "website": 0, "x": 2, "youtube": 0, "linkedin": 1}
    # Newest first, one group per Idea, the Core text with it.
    assert [g["idea"]["id"] for g in page["groups"]] == [other["idea_id"], idea]
    group = page["groups"][1]
    assert group["idea"]["title"] == "Why agents leak data"
    assert group["core_text"]["text"] == CORE
    assert [p["id"] for p in group["pieces"]] == [second["id"], first["id"]]
    assert group["pieces"][1]["url"] == "https://x.com/me/status/1"
    assert group["pieces"][1]["shown_text"] == DRAFTS["X post"]["text"]
    assert unpublished["id"] not in [p["id"] for g in page["groups"] for p in g["pieces"]]

    only_linkedin = client.get("/api/archive", params={"channel": "linkedin"}).json()
    assert [[p["id"] for p in g["pieces"]] for g in only_linkedin["groups"]] == [[second["id"]]]
    assert client.get("/api/archive", params={"channel": "tiktok"}).status_code == 404


def test_the_archive_is_empty_before_anything_is_published(client):
    page = client.get("/api/archive").json()
    assert page["groups"] == []
    assert page["counts"]["all"] == 0
    assert page["search"] == {"passages": 0, "words_only": 0, "reason": ""}


def test_a_blog_post_shows_its_title_and_summary_beside_the_core_text(client, model):
    model()
    piece = _published(client, "website", "blog_post", "https://example.org/blog/leaks")
    [group] = client.get("/api/archive").json()["groups"]
    shown = group["pieces"][0]["shown_text"]
    assert shown.startswith("Title:\nWhy AI agents leak data")
    assert "Summary:" in shown and CORE not in shown
    # Indexed once: the text lives in the Core text's passages, not again in the Piece's.
    piece_text = " ".join(p.text for p in _passages(index.PIECE, piece["id"]))
    assert CORE not in piece_text


def test_a_published_address_can_be_corrected_and_is_still_checked(client, model):
    model()
    piece = _published(client, "x", "x_post", "https://x.com/me/status/1")
    fixed = client.put(
        f"/api/pieces/{piece['id']}/address", json={"url": "https://x.com/me/status/9"}
    )
    assert fixed.json()["url"] == "https://x.com/me/status/9"
    wrong = client.put(f"/api/pieces/{piece['id']}/address", json={"url": "https://youtu.be/x"})
    assert wrong.status_code == 422

    draft = _sent(client, piece["idea_id"], ("x", "x_post"))[-1]
    refused = client.put(f"/api/pieces/{draft['id']}/address", json={"url": "https://x.com/a"})
    assert refused.status_code == 409
    assert refused.json()["error"]["message"] == (
        "A draft Piece cannot be given a corrected address."
    )


# ── In the search index ───────────────────────────────────────────────────────────────


def test_the_archive_is_found_by_words_in_every_subjects_search(client, model):
    model()
    piece = _published(client, "x", "x_post", "https://x.com/me/status/1",
                       text="Prompt injection hides in ordinary web pages.")  # fmt: skip
    answer = _search(client, "ordinary web pages injection")
    [hit] = [h for h in answer["hits"] if h["kind"] == "piece"]
    assert hit["idea_id"] == piece["idea_id"]
    assert hit["title"] == "Why agents leak data"
    assert hit["where"] == "X, X post"
    assert hit["url"] == "https://x.com/me/status/1"
    assert hit["origin"] == "mine"

    core_hits = [h for h in _search(client, "strangers")["hits"] if h["kind"] == "core_text"]
    assert core_hits and core_hits[0]["where"] == "Core text"
    # The Archive is the Author's own writing: it is not among someone else's documents.
    assert [h for h in _search(client, "strangers", "someone_else")["hits"]] == []
    for subject in client.get("/api/subjects").json():
        found = client.get(f"/api/subjects/{subject['id']}/search", params={"q": "strangers"})
        assert any(h["kind"] == "core_text" for h in found.json()["hits"])


def test_the_archive_is_found_by_meaning_once_published(client, model, concepts):
    model()
    _published(client, "x", "x_post", "https://x.com/me/status/1",
               text="Prompt injection hides in ordinary web pages.")  # fmt: skip
    assert ("archive", 2) in concepts.calls  # the Piece and the Core text, at publishing
    assert client.get("/api/archive").json()["search"]["words_only"] == 0
    answer = _search(client, "jailbreaks")
    assert answer["words_only_because"] == ""
    assert answer["hits"][0]["kind"] == "piece"
    assert answer["hits"][0]["found_by"] == ["meaning"]


def test_without_search_by_meaning_the_archive_says_why_and_can_try_again(client, model,
                                                                         monkeypatch):  # fmt: skip
    from rudcon.llm import embeddings
    from tests.fakes import ConceptEmbedder, FailingEmbedder

    model()
    monkeypatch.setattr(embeddings, "get_embedder", FailingEmbedder)
    _published(client, "x", "x_post", "https://x.com/me/status/1")
    state = client.get("/api/archive").json()["search"]
    assert state["passages"] == 2 and state["words_only"] == 2
    assert state["reason"]

    monkeypatch.setattr(embeddings, "get_embedder", ConceptEmbedder)
    monkeypatch.setattr(embeddings, "current_model", lambda: "test/concepts")
    assert client.post("/api/archive/meaning").json() == {"ready": True, "reason": ""}
    assert client.get("/api/archive").json()["search"]["words_only"] == 0


def test_the_core_text_is_indexed_again_only_when_it_changed(client, model):
    model()
    idea = _finished(client)
    first = _published(client, "x", "x_post", "https://x.com/me/status/1", idea=idea)
    core_id = _passages(index.PIECE, first["id"])[0].source_id  # any passage exists
    assert core_id
    core = client.get(f"/api/ideas/{idea}/core-text").json()["core"]
    before = [p.id for p in _all_core_passages()]
    _published(client, "x", "x_post", "https://x.com/me/status/2", idea=idea)
    assert [p.id for p in _all_core_passages()] == before  # unchanged, untouched

    changed = {"text": CORE + " Then strangers win.", "base_revision": core["revision"]}
    client.put(f"/api/ideas/{idea}/core-text", json=changed)
    _published(client, "x", "x_post", "https://x.com/me/status/3", idea=idea)
    after = _all_core_passages()
    assert [p.id for p in after] != before
    assert after[-1].text.endswith("Then strangers win.")


def _all_core_passages() -> list[Passage]:
    with session_scope() as db:
        rows = db.scalars(
            select(Passage).where(Passage.source_kind == index.CORE_TEXT).order_by(Passage.id)
        ).all()
        db.expunge_all()
        return list(rows)


def test_removing_a_subject_leaves_the_archive_alone(client, model):
    model()
    _published(client, "x", "x_post", "https://x.com/me/status/1")
    subjects = client.get("/api/subjects").json()
    assert client.delete(f"/api/subjects/{subjects[0]['id']}").status_code == 204
    assert len(_all_core_passages()) == 1
    assert any(h["kind"] == "core_text" for h in _search(client, "strangers")["hits"])


@pytest.mark.parametrize("whose", ["all", "mine"])
def test_documents_are_still_described_as_documents(client, whose):
    subject = client.get("/api/subjects").json()[0]["id"]
    added = client.post(
        f"/api/subjects/{subject}/documents/note",
        json={"title": "My note", "text": "Strangers write the web pages agents read.",
              "origin": "mine"},
    )  # fmt: skip
    assert added.status_code in (200, 201), added.text
    [hit] = _search(client, "strangers", whose)["hits"]
    assert hit["kind"] == "document"
    assert hit["document_id"] == added.json()["document"]["id"]
    assert hit["idea_id"] is None


def test_pieces_published_before_the_archive_are_taken_in_at_start_up(client, model):
    from rudcon import archive

    model()
    piece = _published(client, "x", "x_post", "https://x.com/me/status/1",
                       text="Prompt injection hides in ordinary web pages.")  # fmt: skip
    with session_scope() as db:
        index.remove_passages(db, index.PIECE, piece["id"])  # as before step 8
    assert not [h for h in _search(client, "ordinary injection")["hits"] if h["kind"] == "piece"]
    assert archive.index_missing() == 1
    assert archive.index_missing() == 0
    assert [h for h in _search(client, "ordinary injection")["hits"] if h["kind"] == "piece"]
