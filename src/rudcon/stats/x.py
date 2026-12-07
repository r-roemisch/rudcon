"""The X Connection (docs/SPEC.md, section 7.2): statistics only, off until the Author
turns it on.

The credentials are the four OAuth 1.0a values of the Author's own X app, in .env; they do
not expire, so there is no sign-in flow. Requests are signed here (lifted from the first
Rudcon's X client). While the Connection is on, Rudcon reads once a day:

- the Author's profile, for the number of followers (GET /2/users/me),
- the Author's own posts of the last 30 days with their numbers (GET /2/users/{id}/tweets),
  which X bills at its cheaper "owned reads" rate.

Prices as read on docs.x.com on 19 November 2026: owned reads $0.001 per resource, user
reads $0.010 per resource, each resource charged once per UTC day. Every read is written
to the spending ledger and counts toward the monthly cap.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import time
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from urllib.parse import parse_qsl, quote, urlsplit

import httpx2 as httpx

from rudcon import spending
from rudcon.config import get_settings
from rudcon.db import ledger_scope
from rudcon.errors import RudconError
from rudcon.stats.store import Reading

API = "https://api.x.com"  # fixed: the X credentials go nowhere else
OWNED_READ_USD = 0.001
USER_READ_USD = 0.010
READ_DAYS = 30  # X keeps click numbers for 30 days
MAX_PAGES = 5  # at most 500 posts a day
TIMEOUT = 30.0

# Tests replace this with a stand-in for X.
TRANSPORT: httpx.AsyncBaseTransport | None = None


class XError(RudconError):
    code = "x"
    status = 502


def monthly_cost(posts_read: int | None) -> float:
    """What a month of daily reads costs: one profile, and every post of the last 30
    days, each day."""
    return round(30 * (USER_READ_USD + OWNED_READ_USD * (posts_read or 0)), 2)


def _encode(value: str) -> str:
    return quote(str(value), safe="-._~")


def oauth_header(
    method: str,
    url: str,
    *,
    consumer_key: str,
    consumer_secret: str,
    token: str,
    token_secret: str,
    nonce: str | None = None,
    timestamp: int | None = None,
) -> str:
    """The Authorization header for one request (OAuth 1.0a, HMAC-SHA1). Query parameters
    are part of the signature."""
    parts = urlsplit(url)
    oauth = {
        "oauth_consumer_key": consumer_key,
        "oauth_nonce": nonce or secrets.token_hex(16),
        "oauth_signature_method": "HMAC-SHA1",
        "oauth_timestamp": str(timestamp or int(time.time())),
        "oauth_token": token,
        "oauth_version": "1.0",
    }
    signed = [*oauth.items(), *parse_qsl(parts.query, keep_blank_values=True)]
    params = "&".join(
        f"{key}={value}" for key, value in sorted((_encode(k), _encode(v)) for k, v in signed)
    )
    base_url = f"{parts.scheme}://{parts.netloc}{parts.path}"
    base = "&".join((method.upper(), _encode(base_url), _encode(params)))
    key = f"{_encode(consumer_secret)}&{_encode(token_secret)}".encode()
    signature = base64.b64encode(hmac.new(key, base.encode(), hashlib.sha1).digest()).decode()
    oauth["oauth_signature"] = signature
    return "OAuth " + ", ".join(f'{_encode(k)}="{_encode(v)}"' for k, v in sorted(oauth.items()))


def _detail(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return ""
    if not isinstance(body, dict):
        return ""
    if body.get("detail") or body.get("title"):
        return str(body.get("detail") or body.get("title"))[:300]
    errors = body.get("errors")
    if isinstance(errors, list) and errors and isinstance(errors[0], dict):
        return str(errors[0].get("message") or errors[0].get("detail") or "")[:300]
    return ""


def _explain(response: httpx.Response) -> XError:
    status = response.status_code
    if status == 401:
        return XError("X rejected the credentials. Check the four X settings in .env.",
                      code="x_credentials", status=409)  # fmt: skip
    if status == 402:
        return XError("Your X developer account has no API credit left. Add credit in X's "
                      "Developer Console, or turn the Connection off.", code="x_credit",
                      status=409)  # fmt: skip
    if status == 403:
        detail = _detail(response) or "no reason given"
        return XError(f"X refused the read: {detail}", code="x_refused", status=409)
    if status == 429:
        return XError("X is limiting requests just now. Rudcon tries again tomorrow.",
                      retry=True)  # fmt: skip
    return XError(f"X answered with an error (HTTP {status}).", retry=status >= 500)


async def _get(path: str, params: dict[str, str], *, cost_each: float, what: str) -> dict:
    """One signed, read-only request, checked against the cap and written to the ledger."""
    settings = get_settings()
    if not settings.x_configured:
        raise XError("The four X credentials are not in .env.", code="x_not_set_up", status=409)
    with ledger_scope() as db:
        spending.ensure_within_cap(db)
    query = "&".join(f"{_encode(k)}={_encode(v)}" for k, v in params.items())
    url = f"{API}{path}" + (f"?{query}" if query else "")
    header = oauth_header(
        "GET",
        url,
        consumer_key=settings.x_consumer_key.get_secret_value().strip(),
        consumer_secret=settings.x_consumer_secret.get_secret_value().strip(),
        token=settings.x_access_token.get_secret_value().strip(),
        token_secret=settings.x_access_token_secret.get_secret_value().strip(),
    )
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT, transport=TRANSPORT) as client:
            response = await client.get(url, headers={"Authorization": header,
                                                      "User-Agent": "Rudcon"})  # fmt: skip
    except httpx.HTTPError as error:
        raise XError(f"X could not be reached ({type(error).__name__}). Try again.",
                     retry=True) from error  # fmt: skip
    body: dict = {}
    if response.status_code == 200:
        try:
            body = response.json()
        except ValueError as error:
            raise XError("X's answer could not be read.", retry=True) from error
    resources = body.get("data") if isinstance(body, dict) else None
    count = len(resources) if isinstance(resources, list) else (1 if resources else 0)
    with ledger_scope() as db:
        spending.record_call(
            db, task="x", model="x-api", provider="x", purpose=what,
            cost_usd=round(count * cost_each, 6), ok=response.status_code == 200,
            error="" if response.status_code == 200 else f"HTTP {response.status_code}",
        )  # fmt: skip
    if response.status_code != 200:
        raise _explain(response)
    return body


async def me() -> dict:
    """The account the credentials belong to, with its followers: the test call."""
    body = await _get("/2/users/me", {"user.fields": "public_metrics"},
                      cost_each=USER_READ_USD, what="x profile")  # fmt: skip
    data = body.get("data") or {}
    if not isinstance(data, dict) or "id" not in data:
        raise XError("X's answer could not be read.", retry=True)
    metrics = data.get("public_metrics") or {}
    return {
        "id": str(data["id"]),
        "username": str(data.get("username", "")),
        "followers": metrics.get("followers_count"),
    }


def post_id(url: str) -> str | None:
    """The post an address points to: x.com/{user}/status/{id}, also on twitter.com."""
    parts = urlsplit(url.strip())
    segments = [s for s in parts.path.split("/") if s]
    if len(segments) >= 3 and segments[1] == "status" and segments[2].isdigit():
        return segments[2]
    return None


async def read(pieces: dict[int, str], today: date | None = None) -> Reading:
    """One daily read: the profile, and the own posts of the last 30 days."""
    profile = await me()
    since = datetime.now(UTC) - timedelta(days=READ_DAYS)
    posts: list[dict] = []
    token = ""
    for _page in range(MAX_PAGES):
        params = {
            "max_results": "100",
            "start_time": since.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "tweet.fields": "created_at,public_metrics",
            "exclude": "retweets,replies",
        }
        if token:
            params["pagination_token"] = token
        body = await _get(f"/2/users/{profile['id']}/tweets", params,
                          cost_each=OWNED_READ_USD, what="x own posts")  # fmt: skip
        posts += [p for p in body.get("data") or [] if isinstance(p, dict)]
        token = str((body.get("meta") or {}).get("next_token") or "")
        if not token:
            break

    by_day: dict[date, int] = defaultdict(int)
    by_id: dict[str, dict] = {}
    for post in posts:
        metrics = post.get("public_metrics") or {}
        impressions = int(metrics.get("impression_count") or 0)
        try:
            day = datetime.fromisoformat(str(post.get("created_at")).replace("Z", "+00:00")).date()
        except ValueError:
            continue
        by_day[day] += impressions
        by_id[str(post.get("id"))] = {
            "impressions": impressions,
            "likes": metrics.get("like_count"),
            "reposts": metrics.get("retweet_count"),
            "replies": metrics.get("reply_count"),
        }
    today = today or datetime.now(UTC).date()
    days = [(today - timedelta(days=n), by_day.get(today - timedelta(days=n), 0), None)
            for n in range(READ_DAYS - 1, -1, -1)]  # fmt: skip
    numbers = {}
    for piece_id, url in pieces.items():
        found = post_id(url)
        if found and found in by_id:
            numbers[piece_id] = by_id[found]
    followers = profile["followers"]
    return Reading(
        account=f"@{profile['username']}" if profile["username"] else "",
        audience=int(followers) if isinstance(followers, int) else None,
        details={"posts_read": len(posts), "monthly_cost_usd": monthly_cost(len(posts))},
        days=days,
        pieces=numbers,
        track_audience=True,
    )
