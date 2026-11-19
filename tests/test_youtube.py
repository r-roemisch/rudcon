"""The YouTube Connection, against a stand-in for Google: the sign-in, reading the numbers,
numbers per Piece, failures, disconnecting, the daily refresh and YouTube's 30-day rule."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import os
from datetime import date, timedelta
from urllib.parse import parse_qs, urlsplit

import httpx2 as httpx
import pytest
from sqlalchemy import func, select, text

from rudcon.config import get_settings
from rudcon.db import session_scope
from rudcon.stats import service, youtube
from rudcon.tables import ChannelSnapshot, Connection, utcnow
from tests.fakes import FakeOpenRouter
from tests.test_pieces import _finished, _sent

TODAY = date.today()
REFRESH_TOKEN = "1//refresh-token-that-must-stay-secret"


def _report(request: httpx.Request) -> httpx.Response:
    params = parse_qs(request.url.query.decode())
    if params["dimensions"] == ["creatorContentType"]:
        rows = [["SHORTS", 900], ["LIVE_STREAM", 300], ["VIDEO_ON_DEMAND", 40], ["STORY", 2]]
        return httpx.Response(200, json={"rows": rows})
    # 60 days: 10 views a day in the earlier 28, 20 a day in the last 28, +1 subscriber a day.
    rows = [[(TODAY - timedelta(days=n)).isoformat(), 20 if n < 28 else 10, 2, 1]
            for n in range(59, -1, -1)]  # fmt: skip
    return httpx.Response(200, json={"rows": rows})


def _videos(request: httpx.Request) -> httpx.Response:
    ids = parse_qs(request.url.query.decode())["id"][0].split(",")
    stats = {"abcdefghijk": {"viewCount": "1234", "likeCount": "56", "commentCount": "7"}}
    return httpx.Response(200, json={"items": [{"id": i, "statistics": stats[i]} for i in ids
                                               if i in stats]})  # fmt: skip


def _channels(subscribers: str = "321") -> httpx.Response:
    return httpx.Response(200, json={"items": [{
        "id": "UC1", "snippet": {"title": "The Author on AI"},
        "statistics": {"subscriberCount": subscribers, "viewCount": "5000", "videoCount": "12",
                       "hiddenSubscriberCount": False},
    }]})  # fmt: skip


def _token(request: httpx.Request) -> httpx.Response:
    form = parse_qs(request.content.decode())
    if form["grant_type"] == ["authorization_code"]:
        return httpx.Response(200, json={"access_token": "a1", "refresh_token": REFRESH_TOKEN,
                                         "scope": " ".join(youtube.SCOPES)})  # fmt: skip
    return httpx.Response(200, json={"access_token": "a2", "expires_in": 3599})


@pytest.fixture
def google(monkeypatch) -> FakeOpenRouter:
    monkeypatch.setenv("RUDCON_GOOGLE_CLIENT_ID", "client-123.apps.googleusercontent.com")
    monkeypatch.setenv("RUDCON_GOOGLE_CLIENT_SECRET", "client-secret")
    get_settings.cache_clear()
    fake = FakeOpenRouter({
        "/token": [_token], "/revoke": [httpx.Response(200)],
        "/youtube/v3/channels": [_channels()], "/v2/reports": [_report],
        "/youtube/v3/videos": [_videos],
    })  # fmt: skip
    monkeypatch.setattr(youtube, "TRANSPORT", fake.transport)
    return fake


def _connect(client) -> httpx.Response:
    address = client.post("/api/connections/youtube/sign-in").json()["url"]
    state = parse_qs(urlsplit(address).query)["state"][0]
    return client.get(f"/connect/youtube/callback?state={state}&code=code-from-google",
                      headers={"Sec-Fetch-Site": "cross-site"}, follow_redirects=False)  # fmt: skip


# ── The sign-in ───────────────────────────────────────────────────────────────────────


def test_without_a_sign_in_client_youtube_says_how_to_set_it_up(client):
    page = client.get("/api/statistics/youtube").json()
    assert page["connection"]["set_up"] is False
    refused = client.post("/api/connections/youtube/sign-in")
    assert refused.status_code == 409
    assert "RUDCON_GOOGLE_CLIENT_ID" in refused.json()["error"]["message"]


def test_the_sign_in_asks_google_for_read_only_access_with_pkce(client, google):
    address = client.post("/api/connections/youtube/sign-in").json()["url"]
    parts = urlsplit(address)
    query = {k: v[0] for k, v in parse_qs(parts.query).items()}
    assert f"{parts.scheme}://{parts.netloc}{parts.path}" == youtube.AUTH_URL
    assert query["redirect_uri"] == "http://127.0.0.1:8000/connect/youtube/callback"
    assert query["scope"].split() == list(youtube.SCOPES)
    assert all(scope.endswith("readonly") for scope in youtube.SCOPES)
    assert query["code_challenge_method"] == "S256" and query["access_type"] == "offline"

    response = client.get(
        f"/connect/youtube/callback?state={query['state']}&code=abc",
        headers={"Sec-Fetch-Site": "cross-site"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/channels/youtube?connection=done"
    [exchange] = [r for r in google.requests if r.url.path == "/token"][:1]
    verifier = parse_qs(exchange.content.decode())["code_verifier"][0]
    expected = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
    assert expected.decode().rstrip("=") == query["code_challenge"]


def _state(client) -> str:
    """Start a sign-in; the one-time state Rudcon sends to Google with it."""
    address = client.post("/api/connections/youtube/sign-in").json()["url"]
    return parse_qs(urlsplit(address).query)["state"][0]


@pytest.mark.parametrize("query", [
    "state=forged&code=abc", "code=abc", "state=forged&error=access_denied",
    "error=access_denied", "error=server_error",
])  # fmt: skip
def test_a_callback_this_rudcon_did_not_start_changes_nothing(client, google, query):
    _state(client)  # a real sign-in is under way meanwhile
    response = client.get(f"/connect/youtube/callback?{query}", follow_redirects=False)
    assert response.headers["location"] == "/channels/youtube"
    connection = client.get("/api/statistics/youtube").json()["connection"]
    assert connection["on"] is False and connection["last_error"] == ""
    assert youtube.read_token() is None
    assert not [r for r in google.requests if r.url.path == "/token"]


def test_a_cancelled_sign_in_says_so(client, google):
    state = _state(client)
    response = client.get(f"/connect/youtube/callback?state={state}&error=access_denied",
                          follow_redirects=False)  # fmt: skip
    assert response.headers["location"] == "/channels/youtube?connection=failed"
    assert "cancelled" in client.get("/api/statistics/youtube").json()["connection"]["last_error"]
    # Over: the same answer a second time changes nothing.
    again = client.get(f"/connect/youtube/callback?state={state}&error=access_denied",
                       follow_redirects=False)  # fmt: skip
    assert again.headers["location"] == "/channels/youtube"


def test_a_sign_in_that_ran_out_of_time_says_so(client, google, monkeypatch):
    state = _state(client)
    monkeypatch.setattr(youtube, "PENDING_SECONDS", -1)
    response = client.get(f"/connect/youtube/callback?state={state}&code=abc",
                          follow_redirects=False)  # fmt: skip
    assert response.headers["location"] == "/channels/youtube?connection=failed"
    last_error = client.get("/api/statistics/youtube").json()["connection"]["last_error"]
    assert "started too long ago" in last_error
    assert youtube.read_token() is None


def test_the_refresh_token_stays_in_a_private_file(client, google):
    _connect(client)
    path = get_settings().connections_dir / "youtube.json"
    assert json.loads(path.read_text())["refresh_token"] == REFRESH_TOKEN
    assert os.stat(path).st_mode & 0o777 == 0o600
    with session_scope() as db:
        dumped = "\n".join(db.connection().connection.iterdump())
    assert REFRESH_TOKEN not in dumped
    assert REFRESH_TOKEN not in get_settings().log_path.read_text()
    assert REFRESH_TOKEN not in client.get("/api/statistics/youtube").text


# ── Reading ───────────────────────────────────────────────────────────────────────────


def test_connecting_reads_the_numbers_at_once(client, google):
    _connect(client)
    page = client.get("/api/statistics/youtube").json()
    assert page["connection"]["on"] is True
    assert page["connection"]["account"] == "The Author on AI"
    numbers = page["numbers"]
    assert numbers["audience"] == 321
    assert numbers["audience_change"] == 28  # +1 a day over the last 28 days
    assert numbers["reach"] == 28 * 20
    assert numbers["reach_before"] == 28 * 10
    assert numbers["window_end"] == TODAY.isoformat()
    assert numbers["details"]["split"] == {"shorts": 900, "livestreams": 300, "other": 42}
    assert numbers["details"]["total_views"] == 5000
    assert len(numbers["days"]) == 60


def test_published_shorts_get_their_numbers_through_the_address(client, google, model):
    model()
    idea = _finished(client)
    piece = _sent(client, idea, ("youtube", "short"))[-1]
    client.post(f"/api/pieces/{piece['id']}/draft", json={})
    client.post(f"/api/pieces/{piece['id']}/approve")
    client.post(f"/api/pieces/{piece['id']}/publish",
                json={"url": "https://www.youtube.com/shorts/abcdefghijk"})  # fmt: skip
    _connect(client)
    page = client.get("/api/statistics/youtube").json()
    [row] = page["pieces"]
    assert row["numbers"]["views"] == 1234 and row["numbers"]["likes"] == 56
    archived = client.get("/api/archive").json()["groups"][0]["pieces"][0]
    assert archived["numbers"]["comments"] == 7


@pytest.mark.parametrize(
    ("url", "found"),
    [("https://www.youtube.com/shorts/abcdefghijk", "abcdefghijk"),
     ("https://youtu.be/abcdefghijk?si=x", "abcdefghijk"),
     ("https://www.youtube.com/watch?v=abcdefghijk&t=3", "abcdefghijk"),
     ("https://youtube.com/live/abcdefghijk", "abcdefghijk"),
     ("https://www.youtube.com/@author", None), ("https://example.com/shorts/abcdefghijk", None)],
)  # fmt: skip
def test_a_video_is_found_from_its_address(url, found):
    assert youtube.video_id(url) == found


def test_without_the_split_the_other_numbers_still_stand(client, google):
    def report(request):
        if "creatorContentType" in request.url.query.decode():
            return httpx.Response(400, json={"error": {"message": "Unknown identifier"}})
        return _report(request)

    google.answers["/v2/reports"] = [report]
    _connect(client)
    numbers = client.get("/api/statistics/youtube").json()["numbers"]
    assert numbers["details"]["split"] is None
    assert numbers["reach"] == 28 * 20


def test_a_failed_refresh_keeps_the_last_numbers_and_says_why(client, google):
    _connect(client)
    google.answers["/youtube/v3/channels"] = [httpx.Response(503, json={})]
    response = client.post("/api/connections/youtube/refresh")
    assert response.status_code == 502
    page = client.get("/api/statistics/youtube").json()
    assert page["numbers"]["audience"] == 321
    assert "HTTP 503" in page["connection"]["last_error"]


def test_withdrawn_access_asks_to_connect_again(client, google):
    _connect(client)
    google.answers["/token"] = [httpx.Response(400, json={"error": "invalid_grant"})]
    response = client.post("/api/connections/youtube/refresh")
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "reconnect"


def test_disconnecting_withdraws_the_access_and_keeps_the_numbers(client, google):
    _connect(client)
    page = client.delete("/api/connections/youtube").json()
    assert page["connection"]["on"] is False and page["connection"]["signed_in"] is False
    assert page["numbers"]["audience"] == 321
    [revoked] = [r for r in google.requests if r.url.path == "/revoke"]
    assert parse_qs(revoked.content.decode())["token"] == [REFRESH_TOKEN]
    assert client.post("/api/connections/youtube/refresh").status_code == 409


# ── Once a day, and YouTube's 30 days ─────────────────────────────────────────────────


def _snapshots() -> int:
    with session_scope() as db:
        return db.scalar(select(func.count()).select_from(ChannelSnapshot))


def test_the_daily_refresh_reads_only_what_is_due(client, google):
    _connect(client)
    asyncio.run(service.refresh_due())
    assert _snapshots() == 1  # refreshed just now: not due
    with session_scope() as db:
        db.get(Connection, "youtube").last_refresh_at = utcnow() - timedelta(hours=21)
    asyncio.run(service.refresh_due())
    assert _snapshots() == 2


def test_numbers_not_rechecked_for_30_days_are_deleted(client, google):
    _connect(client)
    client.delete("/api/connections/youtube")
    with session_scope() as db:
        db.get(Connection, "youtube").last_success_at = utcnow() - timedelta(days=31)
    asyncio.run(service.refresh_due())
    page = client.get("/api/statistics/youtube").json()
    assert page["numbers"] is None
    assert "deleted the numbers" in page["connection"]["last_error"]
    with session_scope() as db:
        assert db.execute(text("SELECT count(*) FROM channel_day")).scalar() == 0


def test_channels_without_a_connection_say_so(client):
    assert client.get("/api/statistics/linkedin").json()["connection"]["kind"] == "none"
    assert client.post("/api/connections/linkedin/refresh").status_code == 404
    assert client.get("/api/statistics/tiktok").status_code == 404
