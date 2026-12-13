"""The Knowledge base: adding every kind of document, searching, marking and removing, and
the rule that a document is never half-added."""

from __future__ import annotations

import asyncio
import time
from pathlib import Path

import httpx2 as httpx
import pytest
from sqlalchemy import func, select, text

from rudcon import db
from rudcon.knowledge import index
from rudcon.llm import embeddings
from tests.conftest import BASE_URL, OWN_ORIGIN
from tests.fakes import ConceptEmbedder, FailingEmbedder
from tests.pdfs import make_pdf

INJECTION = (
    "Indirect prompt injection hides instructions inside a web page or a document that the "
    "model reads while it works on something else."
)


def _subject(client, name: str = "AI security") -> int:
    return next(s["id"] for s in client.get("/api/subjects").json() if s["name"] == name)


def _note(client, subject: int, text_: str = INJECTION, title: str = "", **extra):
    return client.post(
        f"/api/subjects/{subject}/documents/note", json={"title": title, "text": text_, **extra}
    )


def _upload(client, subject: int, name: str, data: bytes, origin: str = "someone_else"):
    return client.post(
        f"/api/subjects/{subject}/documents/file",
        files={"file": (name, data)},
        data={"origin": origin},
    )


def _search(client, subject: int, q: str, whose: str = "all") -> dict:
    response = client.get(f"/api/subjects/{subject}/search", params={"q": q, "whose": whose})
    assert response.status_code == 200
    return response.json()


def _documents(client, subject: int) -> list[dict]:
    return client.get(f"/api/subjects/{subject}/documents").json()


def _stored_files(isolated: Path) -> list[Path]:
    root = isolated / "data" / "documents"
    return [p for p in root.rglob("*") if p.is_file()] if root.exists() else []


# ── Adding, and search by words ───────────────────────────────────────────────────────


def test_a_note_is_found_by_its_words_at_once_and_without_any_key(client):
    subject = _subject(client)
    response = _note(client, subject, title="Prompt injection basics")
    assert response.status_code == 201
    added = response.json()
    assert added["document"]["origin"] == "mine"
    assert added["document"]["kind"] == "note"
    assert added["meaning"]["ready"] is False
    assert "OpenRouter key" in added["meaning"]["reason"]

    found = _search(client, subject, "instructions web page")
    assert found["hits"][0]["title"] == "Prompt injection basics"
    assert found["hits"][0]["found_by"] == ["words"]
    assert "OpenRouter key" in found["words_only_because"]


def test_search_marks_the_words_that_matched(client):
    subject = _subject(client)
    _note(client, subject)
    snippet = _search(client, subject, "injection")["hits"][0]["snippet"]
    assert f"{index.MARK_OPEN}injection{index.MARK_CLOSE}" in snippet


def test_a_note_without_a_title_is_named_after_its_first_line(client):
    subject = _subject(client)
    added = _note(client, subject, text_="Ask vendors where data is stored.\nAnd for how long.")
    assert added.json()["document"]["title"] == "Ask vendors where data is stored."


def test_a_markdown_file_keeps_its_title_and_headings(client, isolated):
    subject = _subject(client)
    markdown = (
        "# Red teaming guide\n\n## Planning\n\nDecide the scope first.\n\n"
        "## Reporting\n\nWrite down every finding with its evidence."
    )
    added = _upload(client, subject, "guide.md", markdown.encode())
    assert added.status_code == 201
    assert added.json()["document"]["title"] == "Red teaming guide"
    assert added.json()["document"]["media_type"] == "text/markdown"
    hit = _search(client, subject, "evidence")["hits"][0]
    assert hit["heading"] == "Red teaming guide > Reporting"
    assert len(_stored_files(isolated)) == 1  # the original is kept


def test_a_text_file_in_a_windows_encoding_is_read(client):
    subject = _subject(client)
    added = _upload(
        client, subject, "notes.txt", "Café owners ask about AI rollout.".encode("cp1252")
    )
    assert added.status_code == 201
    assert _search(client, subject, "rollout")["hits"][0]["title"] == "notes"


def test_a_pdf_is_read_page_by_page(client):
    subject = _subject(client)
    pdf = make_pdf(
        ["Threat modelling starts with the assets.", "Red teaming then probes each defence."],
        title="Securing AI systems",
        outline=[("Threats", 0), ("Testing", 1)],
    )
    added = _upload(client, subject, "securing.pdf", pdf)
    assert added.status_code == 201, added.text
    document = added.json()["document"]
    assert document["title"] == "Securing AI systems"
    assert document["page_count"] == 2
    hit = _search(client, subject, "probes defence")["hits"][0]
    assert hit["page"] == 2
    assert hit["heading"] == "Testing"


@pytest.mark.parametrize(
    ("name", "data", "says"),
    [
        ("report.docx", b"PK\x03\x04", "PDF, Markdown (.md) and text (.txt)"),
        ("tool.exe", b"MZ", "PDF, Markdown (.md) and text (.txt)"),
        ("binary.txt", b"abc\x00\x01\x02", "not a text file"),
        ("empty.md", b"", "empty"),
        ("blank.md", b"   \n\n ", "No text found"),
        ("fake.pdf", b"just text", "not a PDF"),
        ("broken.pdf", b"%PDF-1.4\nthis is not really a pdf", "could not be read"),
        ("scan.pdf", make_pdf([""]), "No text found"),
    ],
)
def test_what_cannot_be_read_is_refused_and_nothing_is_added(client, isolated, name, data, says):
    subject = _subject(client)
    response = _upload(client, subject, name, data)
    assert response.status_code == 422
    assert says in response.json()["error"]["message"]
    assert _documents(client, subject) == []
    assert _stored_files(isolated) == []


def test_a_web_page_is_read_without_its_navigation(client, web):
    subject = _subject(client)
    web.add(
        "https://owasp.example/llm-top-10",
        "<html><head><title>OWASP | LLM risks</title>"
        "<meta property='og:title' content='Top 10 risks for LLM applications'></head>"
        "<body><nav>Home Donate Login</nav><article><h1>Risks</h1>"
        f"<p>{INJECTION}</p><p>{'Excessive agency lets a model act too freely. ' * 4}</p>"
        "</article><footer>Copyright</footer></body></html>",
        **{"content-type": "text/html; charset=utf-8"},
    )
    response = client.post(
        f"/api/subjects/{subject}/documents/web-page",
        json={"url": "https://owasp.example/llm-top-10"},
    )
    assert response.status_code == 201, response.text
    document = response.json()["document"]
    assert document["title"] == "Top 10 risks for LLM applications"
    assert document["url"] == "https://owasp.example/llm-top-10"
    assert document["origin"] == "someone_else"
    assert _search(client, subject, "excessive agency")["hits"]
    assert _search(client, subject, "Donate")["hits"] == []


def test_a_pdf_at_a_web_address_is_read_as_a_pdf(client, web):
    subject = _subject(client)
    web.add(
        "https://standards.example/ai-rmf.pdf",
        make_pdf(["Govern, map, measure and manage AI risk."], title="AI risk framework"),
        **{"content-type": "application/pdf"},
    )
    response = client.post(
        f"/api/subjects/{subject}/documents/web-page",
        json={"url": "standards.example/ai-rmf.pdf"},  # no scheme: https is assumed
    )
    assert response.status_code == 201, response.text
    document = response.json()["document"]
    assert document["media_type"] == "application/pdf"
    assert document["page_count"] == 1
    assert document["title"] == "AI risk framework"


def test_markup_inside_a_page_title_is_left_out():
    from rudcon.knowledge.text import html_title

    page = (
        "<html><head><meta property='og:title' content='&lt;span class=\"mw-page-title-main\""
        "&gt;Use of AI in enterprises&lt;/span&gt;'></head><body></body></html>"
    )
    assert html_title(page) == "Use of AI in enterprises"


@pytest.mark.parametrize(
    "page",
    [
        # Some site builders wrap the whole page in one form.
        "<html><body><nav>Home Donate</nav><form id='site'>{body}</form></body></html>",
        "<html><body><form><nav>Home Donate</nav><article>{body}</article></form></body></html>",
        "<html><body><header><nav>Home Donate</nav><main>{body}</main></header></body></html>",
    ],
)
def test_writing_wrapped_in_a_form_or_header_is_still_read(page):
    from rudcon.knowledge.text import page_text

    body = f"<h1>Risks</h1><p>{INJECTION}</p><p>{'Excessive agency hurts. ' * 8}</p>"
    found = page_text(page.format(body=body))
    assert "Excessive agency hurts." in found and "Indirect prompt injection" in found
    assert "Donate" not in found


def test_markdown_served_as_plain_text_is_read_as_markdown(client, web):
    subject = _subject(client)
    web.add(
        "https://raw.example/repo/main/LLM01_PromptInjection.md",
        "## LLM01:2026 Prompt Injection\n\n### Description\n\nUser prompts alter behaviour.",
        **{"content-type": "text/plain; charset=utf-8"},
    )
    response = client.post(
        f"/api/subjects/{subject}/documents/web-page",
        json={"url": "https://raw.example/repo/main/LLM01_PromptInjection.md"},
    )
    assert response.status_code == 201, response.text
    assert response.json()["document"]["title"] == "LLM01:2026 Prompt Injection"
    assert response.json()["document"]["media_type"] == "text/markdown"
    hit = _search(client, subject, "prompts alter behaviour")["hits"][0]
    assert hit["heading"] == "LLM01:2026 Prompt Injection > Description"


def test_a_pdf_served_as_unknown_bytes_is_still_read_as_a_pdf(client, web):
    subject = _subject(client)
    web.add(
        "https://raw.example/repo/main/top10.pdf",
        make_pdf(["Goal hijack and tool misuse."], title="Agentic Top 10"),
        **{"content-type": "application/octet-stream"},
    )
    response = client.post(
        f"/api/subjects/{subject}/documents/web-page",
        json={"url": "https://raw.example/repo/main/top10.pdf"},
    )
    assert response.status_code == 201, response.text
    assert response.json()["document"]["media_type"] == "application/pdf"


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1:8000/api/health",
        "http://10.0.0.1/",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]/",
        "file:///etc/passwd",
    ],
)
def test_addresses_on_this_machine_or_a_private_network_are_refused(client, web, url):
    subject = _subject(client)
    response = client.post(f"/api/subjects/{subject}/documents/web-page", json={"url": url})
    assert response.status_code == 422
    assert web.requests == []
    assert _documents(client, subject) == []


def test_a_name_or_redirect_leading_into_a_private_network_is_refused(client, web):
    subject = _subject(client)
    web.private_hosts.add("intranet.example")
    web.add("https://blog.example/post", status=302, location="http://intranet.example/")
    for url in ("http://intranet.example/wiki", "https://blog.example/post"):
        response = client.post(f"/api/subjects/{subject}/documents/web-page", json={"url": url})
        assert response.status_code == 422
        assert "Rudcon only reads public web pages" in response.json()["error"]["message"]
    assert _documents(client, subject) == []


def test_a_web_page_that_is_not_there_is_reported(client):
    subject = _subject(client)
    response = client.post(
        f"/api/subjects/{subject}/documents/web-page", json={"url": "https://blog.example/gone"}
    )
    assert response.status_code == 422
    assert "404" in response.json()["error"]["message"]


def test_the_same_document_cannot_be_added_twice_to_a_subject(client):
    subject = _subject(client)
    _note(client, subject, title="First")
    again = _note(client, subject, text_=INJECTION.upper(), title="Second")
    assert again.status_code == 409
    assert "as “First”" in again.json()["error"]["message"]
    other = _subject(client, "AI development")
    assert _note(client, other).status_code == 201


def test_searches_stay_inside_their_subject(client):
    security, development = _subject(client), _subject(client, "AI development")
    _note(client, security)
    assert _search(client, development, "injection")["hits"] == []


def test_common_words_alone_do_not_make_a_match(client):
    subject = _subject(client)
    _note(client, subject, title="Budgets", text_="It is a question of money for the team.")
    _note(client, subject)
    hits = _search(client, subject, "tricking a chatbot into ignoring its rules")["hits"]
    assert [hit["title"] for hit in hits] == []
    assert _search(client, subject, "the")["hits"]  # a query of only common words still works


def test_search_input_is_never_treated_as_search_syntax(client):
    subject = _subject(client)
    _note(client, subject)
    for query in ['"unbalanced', "injection AND (OR*", "NEAR(a b)", "-", "*", "' OR 1=1 --"]:
        _search(client, subject, query)  # answers 200, whatever it finds


def test_marking_a_document_changes_which_searches_find_it(client):
    subject = _subject(client)
    document = _note(client, subject).json()["document"]
    assert _search(client, subject, "injection", "mine")["hits"]
    assert _search(client, subject, "injection", "someone_else")["hits"] == []

    changed = client.patch(f"/api/documents/{document['id']}", json={"origin": "someone_else"})
    assert changed.json()["origin"] == "someone_else"
    assert _search(client, subject, "injection", "mine")["hits"] == []
    assert _search(client, subject, "injection", "someone_else")["hits"]


def test_a_renamed_document_is_found_by_its_new_title(client):
    subject = _subject(client)
    document = _note(client, subject, title="Untitled thoughts").json()["document"]
    client.patch(f"/api/documents/{document['id']}", json={"title": "Quarterly threat briefing"})
    assert _search(client, subject, "quarterly briefing")["hits"][0]["title"] == (
        "Quarterly threat briefing"
    )


def test_a_document_can_be_read_back_in_full(client):
    subject = _subject(client)
    document = _note(client, subject, title="Basics").json()["document"]
    shown = client.get(f"/api/documents/{document['id']}").json()
    assert shown["text"] == INJECTION
    assert shown["subject_name"] == "AI security"


def test_removing_a_document_removes_its_passages_and_its_file(client, isolated):
    subject = _subject(client)
    document = _upload(client, subject, "guide.md", b"# Guide\n\nRotate keys every month.").json()
    assert len(_stored_files(isolated)) == 1
    assert client.delete(f"/api/documents/{document['document']['id']}").status_code == 204
    assert _documents(client, subject) == []
    assert _search(client, subject, "rotate keys")["hits"] == []
    assert _stored_files(isolated) == []
    with db.session_scope() as session:
        assert session.scalar(text("SELECT count(*) FROM passage")) == 0
        assert session.scalar(text("SELECT count(*) FROM passage_fts")) == 0


# ── Search by meaning ─────────────────────────────────────────────────────────────────


def test_with_an_embedding_model_a_document_is_found_by_meaning(client, concepts):
    subject = _subject(client)
    added = _note(client, subject, text_="Cars need regular service to stay safe.")
    assert added.json()["meaning"] == {"ready": True, "reason": ""}
    assert added.json()["document"]["searchable_by_meaning"] is True

    found = _search(client, subject, "automobile")
    assert found["words_only_because"] == ""
    assert found["hits"][0]["found_by"] == ["meaning"]  # no word in common
    assert _search(client, subject, "cars service")["hits"][0]["found_by"] == ["meaning", "words"]
    assert ("knowledge base", 1) in concepts.calls
    assert ("search", 1) in concepts.calls


def test_a_result_says_how_close_in_meaning_it_is(client, concepts):
    subject = _subject(client)
    _note(client, subject, text_="Cars need regular service to stay safe.", title="Cars")
    _note(client, subject, text_="Budget and cost of the pilot, with a car pool.", title="Money")
    # The same meaning and no word in common: close to 1, whatever its place in the list.
    [cars, money] = _search(client, subject, "automobile")["hits"]
    assert (cars["title"], cars["found_by"]) == ("Cars", ["meaning"])
    assert cars["meaning_score"] > 0.99 > money["meaning_score"]
    # Found by words too, it keeps its match by meaning: the merge's own score is not it.
    both = _search(client, subject, "cars service")["hits"][0]
    assert both["found_by"] == ["meaning", "words"] and both["meaning_score"] > 0.99


def test_a_result_found_by_words_alone_has_no_match_by_meaning(client):
    subject = _subject(client)
    _note(client, subject, text_="Cars need regular service to stay safe.")
    [hit] = _search(client, subject, "cars")["hits"]
    assert hit["found_by"] == ["words"] and hit["meaning_score"] is None


def test_the_merge_keeps_the_best_match_by_meaning_and_the_order_it_always_made():
    def hit(passage: int, way: str, meaning: float | None = None) -> index.Hit:
        return index.Hit(passage, "document", 1, f"p{passage}", meaning or 0.0, {way}, meaning)

    by_words = [hit(1, "words"), hit(2, "words")]
    once = [hit(3, "meaning", 0.9), hit(2, "meaning", 0.0), hit(4, "meaning", -0.2)]
    again = [hit(2, "meaning", 0.4), hit(4, "meaning", -0.5)]  # the question reworded
    merged = index.fuse(by_words, once, again)
    # A place in the list says how often and how high a passage was found, not how close it
    # is: passages 2 and 4, found more than once, stand before the closest one, passage 3.
    assert [h.passage_id for h in merged] == [2, 4, 1, 3]
    assert [h.meaning for h in merged] == [0.4, -0.2, None, 0.9]
    assert merged[0].found_by == {"words", "meaning"}
    assert merged[0].score == pytest.approx(1 / 61 + 1 / 61 + 1 / 60)


def test_search_by_meaning_keeps_to_the_subject_and_the_mark(client, concepts):
    security, development = _subject(client), _subject(client, "AI development")
    _note(client, security, text_="Jailbreak attempts against chat assistants.")
    assert _search(client, development, "injection")["hits"] == []
    assert _search(client, security, "injection", "someone_else")["hits"] == []
    assert _search(client, security, "injection", "mine")["hits"][0]["found_by"] == ["meaning"]


def test_a_failed_embedding_keeps_the_document_searchable_by_words(
    client, fake_embedding_model, monkeypatch
):
    subject = _subject(client)
    monkeypatch.setattr(embeddings, "get_embedder", FailingEmbedder)
    added = _note(client, subject)
    assert added.status_code == 201
    assert added.json()["meaning"]["ready"] is False
    assert "HTTP 503" in added.json()["meaning"]["reason"]

    [listed] = _documents(client, subject)
    assert listed["searchable_by_meaning"] is False
    assert "HTTP 503" in listed["meaning_error"]
    assert _search(client, subject, "injection")["hits"]  # still found by its words

    embedder = ConceptEmbedder()
    monkeypatch.setattr(embeddings, "get_embedder", lambda: embedder)
    retried = client.post(f"/api/documents/{listed['id']}/meaning")
    assert retried.json() == {"ready": True, "reason": ""}
    [listed] = _documents(client, subject)
    assert listed["searchable_by_meaning"] is True
    assert listed["meaning_error"] == ""


def test_a_whole_subject_can_be_made_searchable_by_meaning_at_once(
    client, fake_embedding_model, monkeypatch
):
    subject = _subject(client)
    monkeypatch.setattr(embeddings, "get_embedder", FailingEmbedder)
    _note(client, subject, text_="Benchmarks measure model quality.")
    _note(client, subject, text_="Budgets limit what a team can spend.")
    assert not any(d["searchable_by_meaning"] for d in _documents(client, subject))

    monkeypatch.setattr(embeddings, "get_embedder", ConceptEmbedder)
    assert client.post(f"/api/subjects/{subject}/meaning").json()["ready"] is True
    assert all(d["searchable_by_meaning"] for d in _documents(client, subject))


def test_a_failure_while_filing_a_document_adds_none_of_it(client, isolated, monkeypatch):
    subject = _subject(client)

    def broken(*args, **kwargs):
        raise RuntimeError("the disk is full")

    monkeypatch.setattr(index, "index_passages", broken)
    response = _upload(client, subject, "guide.md", b"# Guide\n\nRotate keys every month.")
    assert response.status_code == 500
    assert _documents(client, subject) == []
    assert _stored_files(isolated) == []


def test_removing_a_document_removes_its_vectors(client, concepts):
    subject = _subject(client)
    document = _note(client, subject, text_="Cars need regular service.").json()["document"]
    client.delete(f"/api/documents/{document['id']}")
    assert _search(client, subject, "automobile")["hits"] == []
    with db.session_scope() as session:
        assert session.scalar(text(f"SELECT count(*) FROM {index.VEC_TABLE}")) == 0


def test_a_new_embedding_model_needs_the_documents_made_searchable_again(client, concepts):
    subject = _subject(client)
    _note(client, subject, text_="Cars need regular service.")
    concepts.model = "test/another-model"
    found = _search(client, subject, "automobile")
    assert "embedding Model has changed" in found["words_only_because"]
    assert _documents(client, subject)[0]["searchable_by_meaning"] is False
    assert client.post(f"/api/subjects/{subject}/meaning").json()["ready"] is True
    assert _search(client, subject, "automobile")["hits"][0]["found_by"] == ["meaning"]


def test_the_status_says_why_search_is_by_words_only(client):
    status = client.get("/api/knowledge/status").json()
    assert status["meaning_search"] is False
    assert "RUDCON_OPENROUTER_API_KEY" in status["words_only_because"]
    assert status["embedding_model"] == "openai/text-embedding-3-small"


def test_passage_counts_are_listed(client):
    subject = _subject(client)
    _note(client, subject, text_="\n\n".join([INJECTION] * 12))
    [listed] = _documents(client, subject)
    with db.session_scope() as session:
        stored = session.scalar(select(func.count()).select_from(index.Passage))
    assert listed["passages"] == stored > 1


# ── Adding a long document ────────────────────────────────────────────────────────────


async def test_adding_a_long_document_keeps_the_rest_of_rudcon_answering(app, monkeypatch):
    real = index.index_passages

    def slow(*args, **kwargs):
        time.sleep(0.8)  # as long as the passages of a long book take
        return real(*args, **kwargs)

    monkeypatch.setattr(index, "index_passages", slow)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url=BASE_URL,
                                 headers={"Origin": OWN_ORIGIN}) as client:  # fmt: skip
        subject = (await client.get("/api/subjects")).json()[0]["id"]
        note = {"title": "A long note", "text": "Agents read the web. " * 200, "origin": "mine"}
        started = time.monotonic()
        adding = asyncio.create_task(
            client.post(f"/api/subjects/{subject}/documents/note", json=note)
        )
        await asyncio.sleep(0.2)  # the note is being stored now
        health = await client.get("/api/health")
        answered = time.monotonic() - started
        added = await adding
    assert health.status_code == 200 and added.status_code == 201
    assert answered < 0.6, f"the server answered after {answered:.2f}s, not at once"
