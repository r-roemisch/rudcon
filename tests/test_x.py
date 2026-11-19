"""The X Connection, against a stand-in for X: off until turned on, the test call, the
daily read of the Author's own posts, numbers per Piece, the cost, and the cap."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, unquote

import httpx2 as httpx
import pytest
from sqlalchemy import select

from rudcon.config import get_settings
from rudcon.db import session_scope
from rudcon.stats import x
from rudcon.tables import ModelCall
from tests.fakes import FakeOpenRouter
from tests.test_pieces import _finished, _sent

NOW = datetime.now(UTC)


def _me(followers: int = 150) -> httpx.Response:
    metrics = {"followers_count": followers}
    data = {"id": "42", "username": "the_author", "public_metrics": metrics}
    return httpx.Response(200, json={"data": data})


def _post(post_id: str, days_ago: int, impressions: int) -> dict:
    created = (NOW - timedelta(days=days_ago)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    return {"id": post_id, "created_at": created, "text": "…",
            "public_metrics": {"impression_count": impressions, "like_count": 3,
                               "retweet_count": 1, "reply_count": 2}}  # fmt: skip


def _timeline(request: httpx.Request) -> httpx.Response:
    params = parse_qs(request.url.query.decode())
    if "pagination_token" not in params:
        posts = [_post("1001", 1, 500), _post("1002", 1, 100)]
        return httpx.Response(200, json={"data": posts, "meta": {"next_token": "page2"}})
    return httpx.Response(200, json={"data": [_post("1003", 40, 7)], "meta": {}})


@pytest.fixture
def credentials(monkeypatch) -> None:
    for name in ("CONSUMER_KEY", "CONSUMER_SECRET", "ACCESS_TOKEN", "ACCESS_TOKEN_SECRET"):
        monkeypatch.setenv(f"RUDCON_X_{name}", f"test-{name.lower()}")
    get_settings.cache_clear()


@pytest.fixture
def platform(credentials, monkeypatch) -> FakeOpenRouter:
    fake = FakeOpenRouter({"/2/users/me": [_me()], "/2/users/42/tweets": [_timeline]})
    monkeypatch.setattr(x, "TRANSPORT", fake.transport)
    return fake


def _ledger() -> list[tuple[str, float]]:
    with session_scope() as db:
        rows = db.scalars(select(ModelCall).where(ModelCall.task == "x").order_by(ModelCall.id))
        return [(row.purpose, row.cost_usd) for row in rows]


def test_the_signature_matches_xs_own_worked_example():
    header = x.oauth_header(
        "POST",
        "https://api.twitter.com/1.1/statuses/update.json?include_entities=true"
        "&status=Hello%20Ladies%20%2B%20Gentlemen%2C%20a%20signed%20OAuth%20request%21",
        consumer_key="xvz1evFS4wEEPTGEFPHBog",
        consumer_secret="kAcSOqF21Fu85e7zjz7ZN2U4ZRhfV3WpwPAoE3Z7kBw",
        token="370773112-GmHxMAgYyLbNEtIKZeRNFsMKPR9EyMZeS9weJAEb",
        token_secret="LswwdoUaIvS8ltyTt5jkRh4J50vUPVVHtR2YPi5kE",
        nonce="kYjzVBB8Y0ZFabxSWbWovY3uYSQ2pTgmZeNu2VS4cg",
        timestamp=1318622958,
    )
    signature = header.split('oauth_signature="')[1].split('"')[0]
    assert unquote(signature) == "hCtSmYh+iHYCEqBWrE7C7hYmtUk="


def test_without_credentials_the_switch_stays_off(client):
    connection = client.get("/api/statistics/x").json()["connection"]
    assert connection["kind"] == "x"
    assert connection["credentials"] is False and connection["on"] is False
    refused = client.post("/api/connections/x/on")
    assert refused.status_code == 409
    assert "not in .env" in refused.json()["error"]["message"]


def test_turning_on_makes_one_test_call_then_reads_the_own_posts(client, platform, model):
    model()
    idea = _finished(client)
    piece = _sent(client, idea, ("x", "x_post"))[-1]
    client.post(f"/api/pieces/{piece['id']}/draft", json={})
    client.post(f"/api/pieces/{piece['id']}/approve")
    client.post(f"/api/pieces/{piece['id']}/publish",
                json={"url": "https://x.com/the_author/status/1001"})  # fmt: skip

    page = client.post("/api/connections/x/on").json()
    connection = page["connection"]
    assert connection["on"] is True and connection["account"] == "@the_author"
    assert page["numbers"]["audience"] == 150
    # Impressions by the day the post went out; the 40-day-old post is outside the 28 days.
    assert page["numbers"]["reach"] == 600
    assert page["pieces"][0]["numbers"] == {
        "impressions": 500, "likes": 3, "reposts": 1, "replies": 2,
        "taken_at": page["pieces"][0]["numbers"]["taken_at"],
    }  # fmt: skip
    # The test call, then one read: profile again, and two pages of own posts.
    paths = [r.url.path for r in platform.requests]
    assert paths == ["/2/users/me", "/2/users/me", "/2/users/42/tweets", "/2/users/42/tweets"]
    first_page = parse_qs(platform.requests[2].url.query.decode())
    assert first_page["exclude"] == ["retweets,replies"]
    assert all(r.headers["authorization"].startswith("OAuth ") for r in platform.requests)
    assert all(r.method == "GET" for r in platform.requests)
    # Every read is in the ledger at X's prices, and the month's cost is estimated.
    assert _ledger() == [("x profile", 0.01), ("x profile", 0.01), ("x own posts", 0.002),
                         ("x own posts", 0.001)]  # fmt: skip
    assert connection["monthly_cost_usd"] == x.monthly_cost(3) == 0.39


def test_a_change_in_followers_counts_for_the_day(client, platform):
    client.post("/api/connections/x/on")
    platform.answers["/2/users/me"] = [_me(158)]
    numbers = client.post("/api/connections/x/refresh").json()["numbers"]
    assert numbers["audience"] == 158
    assert numbers["audience_change"] == 8


def test_changes_in_followers_add_up_over_several_refreshes_in_a_day(client, platform):
    client.post("/api/connections/x/on")
    platform.answers["/2/users/me"] = [_me(158)]
    client.post("/api/connections/x/refresh")
    platform.answers["/2/users/me"] = [_me(168)]
    numbers = client.post("/api/connections/x/refresh").json()["numbers"]
    assert numbers["audience_change"] == 18
    # A refresh with no new followers keeps the day's change.
    numbers = client.post("/api/connections/x/refresh").json()["numbers"]
    assert numbers["audience_change"] == 18


def test_turning_off_stops_the_reads_and_keeps_the_numbers(client, platform):
    client.post("/api/connections/x/on")
    page = client.post("/api/connections/x/off").json()
    assert page["connection"]["on"] is False
    assert page["numbers"]["audience"] == 150
    assert client.post("/api/connections/x/refresh").status_code == 409


def test_rejected_credentials_leave_the_connection_off(client, platform):
    platform.answers["/2/users/me"] = [httpx.Response(401, json={"title": "Unauthorized"})]
    refused = client.post("/api/connections/x/on")
    assert refused.status_code == 409
    assert "rejected the credentials" in refused.json()["error"]["message"]
    assert client.get("/api/statistics/x").json()["connection"]["on"] is False


def test_the_daily_read_stops_at_the_cap(client, platform):
    client.post("/api/connections/x/on")
    client.put("/api/spending/cap", json={"cap_usd": 0})
    before = len(platform.requests)
    response = client.post("/api/connections/x/refresh")
    assert response.status_code == 402
    assert len(platform.requests) == before
    assert "cap" in client.get("/api/statistics/x").json()["connection"]["last_error"]


@pytest.mark.parametrize(
    ("url", "found"),
    [("https://x.com/the_author/status/1001", "1001"), ("https://twitter.com/a/status/9?s=20", "9"),
     ("https://x.com/the_author", None), ("https://x.com/i/web/status/abc", None)],
)  # fmt: skip
def test_a_post_is_found_from_its_address(url, found):
    assert x.post_id(url) == found


def test_the_monthly_cost_follows_xs_prices():
    assert x.monthly_cost(0) == 0.3  # one profile read a day
    assert x.monthly_cost(30) == 1.2  # and 30 recent posts read each day
