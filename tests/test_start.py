"""The start page (tiles, best Pieces, what is waiting) and Demo mode, which shows sample
data kept apart from the Author's own."""

from __future__ import annotations

import asyncio
from datetime import date, timedelta

from sqlalchemy import text

from rudcon import demo, pieces, running
from rudcon.config import get_settings
from rudcon.db import ledger_scope, session_scope
from rudcon.stats import service, store
from rudcon.tables import Connection, utcnow
from tests.test_pieces import _finished, _sent


def _record(channel: str, audience: int, pieces: dict[int, dict]) -> None:
    days = [(date.today() - timedelta(days=n), 10, 1) for n in range(55, -1, -1)]
    with session_scope() as db:
        store.record(db, channel, store.Reading(account="me", audience=audience, days=days,
                                                pieces=pieces))  # fmt: skip
        store.connection(db, channel).on = True


# ── The start page ────────────────────────────────────────────────────────────────────


def test_an_empty_start_page_says_what_each_channel_has(client):
    page = client.get("/api/start").json()
    assert [(t["channel"], t["kind"], t["on"], t["numbers"]) for t in page["tiles"]] == [
        ("website", "none", False, None), ("x", "x", False, None),
        ("youtube", "youtube", False, None), ("linkedin", "none", False, None),
    ]  # fmt: skip
    assert page["best"] == []
    assert page["waiting"]["ideas_to_look_at"] == 0 and page["waiting"]["ideas_to_decide"] == 0


def test_what_is_waiting_is_counted_where_it_waits(client, model):
    model()
    client.post("/api/ideas", json={"title": "Just captured"})
    weighed = client.post("/api/ideas", json={"title": "Being weighed"}).json()["id"]
    client.post(f"/api/ideas/{weighed}/decide")
    idea = _finished(client)
    started = client.post("/api/ideas", json={"title": "In work"}).json()["id"]
    client.post(f"/api/ideas/{started}/core-text")
    x_post, short, linkedin = _sent(client, idea, ("x", "x_post"), ("youtube", "short"),
                                    ("linkedin", "linkedin_post"))  # fmt: skip
    for piece in (x_post, short):
        client.post(f"/api/pieces/{piece['id']}/draft", json={})
    client.post(f"/api/pieces/{short['id']}/approve")
    waiting = client.get("/api/start").json()["waiting"]
    assert waiting["ideas_to_look_at"] == 1 and waiting["ideas_to_decide"] == 1
    assert waiting["core_texts_in_work"] == 1
    assert waiting["to_approve"] == {"total": 1, "by_channel": {"x": 1}}
    assert waiting["to_draft"] == {"total": 1, "by_channel": {"linkedin": 1}}
    assert waiting["to_hand_off"] == {"total": 1, "by_channel": {"youtube": 1}}


def test_the_thing_waiting_longest_is_offered_to_continue_with(client, model):
    model()
    assert client.get("/api/start").json()["waiting"]["longest"] is None
    captured = client.post("/api/ideas", json={"title": "Just captured"}).json()["id"]
    longest = client.get("/api/start").json()["waiting"]["longest"]
    assert (longest["kind"], longest["idea_id"]) == ("look_at", captured)  # nothing else waits
    weighed = client.post("/api/ideas", json={"title": "Being weighed"}).json()["id"]
    client.post(f"/api/ideas/{weighed}/decide")
    longest = client.get("/api/start").json()["waiting"]["longest"]
    assert (longest["kind"], longest["idea_id"], longest["piece_id"]) == ("decide", weighed, None)
    assert longest["since"].endswith("Z")
    idea = _finished(client)
    (short,) = _sent(client, idea, ("youtube", "short"))
    with session_scope() as db:  # the Idea on Deciding has waited less long than the Short
        db.execute(text("UPDATE idea SET deciding_since = :now WHERE id = :id"),
                   {"now": utcnow(), "id": weighed})  # fmt: skip
    longest = client.get("/api/start").json()["waiting"]["longest"]
    assert (longest["kind"], longest["piece_id"], longest["channel"]) == (
        "draft", short["id"], "youtube",
    )  # fmt: skip
    assert longest["format_name"] == "Short" and longest["idea_id"] == idea


def test_tiles_carry_numbers_and_the_best_pieces_rank_across_channels(client, model):
    model()
    idea = _finished(client)
    ids = []
    for channel, fmt, url in (("x", "x_post", "https://x.com/a/status/1"),
                              ("youtube", "short", "https://youtu.be/abcdefghijk")):  # fmt: skip
        piece = _sent(client, idea, (channel, fmt))[-1]
        client.post(f"/api/pieces/{piece['id']}/draft", json={})
        client.post(f"/api/pieces/{piece['id']}/approve")
        client.post(f"/api/pieces/{piece['id']}/publish", json={"url": url})
        ids.append(piece["id"])
    _record("x", 100, {ids[0]: {"impressions": 900, "likes": 4}})
    _record("youtube", 50, {ids[1]: {"views": 1200, "likes": 9}})
    page = client.get("/api/start").json()
    youtube = next(t for t in page["tiles"] if t["channel"] == "youtube")
    assert youtube["on"] is True
    assert youtube["numbers"]["audience"] == 50 and youtube["numbers"]["reach"] == 280
    assert [(b["channel"], b["score"], b["score_label"]) for b in page["best"]] == [
        ("youtube", 1200, "views"), ("x", 900, "impressions"),
    ]  # fmt: skip


def test_opening_the_start_page_reads_only_old_numbers(client, monkeypatch):
    read = []

    async def fake_refresh(channel):
        read.append(channel)

    monkeypatch.setattr(service, "refresh", fake_refresh)
    _record("youtube", 50, {})
    _record("x", 100, {})
    client.post("/api/start/refresh")
    assert read == []  # both just read
    with session_scope() as db:
        db.get(Connection, "youtube").last_refresh_at = utcnow() - timedelta(hours=2)
        db.get(Connection, "x").last_refresh_at = utcnow() - timedelta(hours=2)
    client.post("/api/start/refresh")
    assert read == ["youtube"]  # X is read once a day
    client.post("/api/start/refresh?force=true")
    assert sorted(read[1:]) == ["x", "youtube"]


# ── Demo mode ─────────────────────────────────────────────────────────────────────────


def test_demo_mode_shows_samples_and_leaves_the_real_data_alone(client):
    client.post("/api/ideas", json={"title": "My real Idea"})
    real_subjects = len(client.get("/api/subjects").json())

    assert client.put("/api/settings/demo", json={"on": True}).json() == {"demo": True}
    assert client.get("/api/health").json()["demo"] is True
    assert get_settings().demo_flag.exists()
    ideas = client.get("/api/ideas", params={"status": "open"}).json()["ideas"]
    assert "My real Idea" not in [i["title"] for i in ideas]
    assert len(ideas) == 9
    assert [s["name"] for s in client.get("/api/subjects").json()] == ["AI security"]
    page = client.get("/api/start").json()
    assert all(t["numbers"] for t in page["tiles"] if t["kind"] != "none")
    assert page["best"] and page["waiting"]["to_hand_off"]["total"] == 2
    statuses = {p["status"] for g in client.get("/api/archive").json()["groups"]
                for p in g["pieces"]}  # fmt: skip
    assert statuses == {"published"}
    subject = client.get("/api/subjects").json()[0]["id"]

    def kinds(q: str) -> set[str]:
        found = client.get(f"/api/subjects/{subject}/search", params={"q": q}).json()["hits"]
        return {hit["kind"] for hit in found}

    assert "document" in kinds("support bot")  # the sample Knowledge base
    assert "core_text" in kinds("spreadsheet")  # the sample Archive
    # The reviewer's tour: the first Idea's chat holds an answer that cites a passage.
    leaks = next(i for i in ideas if i["title"].startswith("Why AI agents leak data"))
    author, answer = client.get(f"/api/ideas/{leaks['id']}/chat").json()["messages"]
    assert author["role"] == "author" and answer["status"] == "done"
    [source] = answer["sources"]
    assert source["id"] == "P1" and "[P1]" in answer["text"] and answer["inserts"]
    document = client.get(f"/api/documents/{source['document_id']}")
    assert document.status_code == 200 and document.json()["title"] == source["title"]
    # Every step of finding an Idea has samples: Inspiration, Ideas and Deciding.
    waiting = client.get("/api/suggestions").json()["suggestions"]
    assert len(waiting) == 5 and len({s["run_id"] for s in waiting}) == 2
    assert len(client.get("/api/ideas", params={"stage": "new"}).json()["ideas"]) == 2
    deciding = client.get("/api/ideas", params={"stage": "deciding"}).json()["ideas"]
    weighed = next(i for i in deciding if i["judged"])
    assert len(deciding) == 2 and weighed["done_check"]["summary"] and weighed["links"]

    assert client.put("/api/settings/demo", json={"on": False}).json() == {"demo": False}
    assert client.get("/api/health").json()["demo"] is False
    titles = [
        i["title"] for i in client.get("/api/ideas", params={"status": "open"}).json()["ideas"]
    ]
    assert titles == ["My real Idea"]
    assert len(client.get("/api/subjects").json()) == real_subjects


def test_demo_mode_never_reads_the_real_platforms(client):
    client.put("/api/settings/demo", json={"on": True})
    refused = client.post("/api/connections/youtube/refresh")
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "demo"
    assert client.post("/api/connections/x/on").json()["error"]["code"] == "demo"
    assert client.post("/api/connections/youtube/sign-in").json()["error"]["code"] == "demo"
    asyncio.run(service.refresh_due())  # nothing to do, and no failure recorded
    assert client.get("/api/statistics/youtube").json()["connection"]["last_error"] == ""
    # The screens say so, rather than "Connected" or "Not set up".
    for channel in ("youtube", "x"):
        assert client.get(f"/api/statistics/{channel}").json()["connection"]["demo"] is True
    client.put("/api/settings/demo", json={"on": False})
    assert client.get("/api/statistics/x").json()["connection"]["demo"] is False


def test_money_spent_in_demo_mode_counts_toward_the_real_cap(client, model):
    fake = model()
    client.put("/api/settings/demo", json={"on": True})
    page = client.get("/api/channels/youtube").json()
    [waiting] = [p for p in page["in_work"] if not p["drafted"]]
    assert client.post(f"/api/pieces/{waiting['id']}/draft", json={}).status_code == 200
    with ledger_scope() as db:
        calls = db.execute(text("SELECT task FROM model_call ORDER BY id")).scalars().all()
    assert calls == ["adapt", "judge"]  # the draft, and whether it reads as AI-written

    client.put("/api/settings/demo", json={"on": False})
    assert client.get("/api/models").json()["spending"]["calls"] == 2
    client.put("/api/spending/cap", json={"cap_usd": 0})
    client.put("/api/settings/demo", json={"on": True})
    before = len(fake.requests)
    refused = client.post(f"/api/pieces/{waiting['id']}/draft", json={})
    assert refused.status_code == 402
    assert len(fake.requests) == before


def test_the_samples_are_built_once_and_anew_when_they_change(client, monkeypatch):
    client.put("/api/settings/demo", json={"on": True})
    client.post("/api/ideas", json={"title": "Added during the demo"})
    client.put("/api/settings/demo", json={"on": False})
    client.put("/api/settings/demo", json={"on": True})
    titles = [
        i["title"] for i in client.get("/api/ideas", params={"status": "open"}).json()["ideas"]
    ]
    assert "Added during the demo" in titles  # kept: the samples were not rebuilt

    monkeypatch.setattr(demo, "SAMPLE_VERSION", demo.SAMPLE_VERSION + 1)
    client.put("/api/settings/demo", json={"on": True})
    titles = [
        i["title"] for i in client.get("/api/ideas", params={"status": "open"}).json()["ideas"]
    ]
    assert "Added during the demo" not in titles and len(titles) == 9


def test_demo_mode_is_switched_only_when_no_work_runs(client, model):
    model()
    piece = _sent(client, _finished(client), ("x", "x_post"))[-1]
    # As if a Piece were being drafted for the Author's own data.
    with running.job("draft", piece["id"]):
        refused = client.put("/api/settings/demo", json={"on": True})
        assert refused.status_code == 409
        message = refused.json()["error"]["message"]
        assert message == ("Switching Demo mode has to wait until Rudcon has finished a Piece "
                           "being drafted.")  # fmt: skip
        assert get_settings().demo_on is False
    assert client.put("/api/settings/demo", json={"on": True}).json() == {"demo": True}


def test_a_request_that_writes_counts_as_running_work(client, model, monkeypatch):
    model()
    piece = _sent(client, _finished(client), ("x", "x_post"))[-1]
    seen = []

    async def draft(piece_id, note="", *, update=False):
        seen.extend(running.what_runs())

    monkeypatch.setattr(pieces, "draft", draft)
    client.post(f"/api/pieces/{piece['id']}/draft", json={})
    assert seen == ["a Piece being drafted"]
    assert running.what_runs() == []


def test_no_request_is_let_in_while_demo_mode_is_switched(client):
    with running.alone("Switching Demo mode"):
        for refused in (client.post("/api/ideas", json={"title": "Now"}),
                        client.get("/api/ideas")):  # fmt: skip
            assert refused.status_code == 503
            assert refused.json()["error"]["code"] == "switching"
    assert client.get("/api/ideas").status_code == 200
