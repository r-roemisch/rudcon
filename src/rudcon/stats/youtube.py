"""The YouTube Connection (docs/SPEC.md, sections 7.1 and 7.3).

The Author connects once through Google's sign-in, with read-only access. Rudcon is a
"Desktop app" in Google's terms: the sign-in comes back to this machine (a loopback
address), protected by a one-time state and PKCE. The refresh token is kept in a file in
the data folder that only the Author can read, never in the database, the browser or the
log (section 10).

At each refresh Rudcon reads, all read-only and free:

- the channel's title, subscribers and total views (YouTube Data API),
- views and subscriber changes per day for the last 90 days (YouTube Analytics API),
- the last 28 days' views split into Shorts, Livestreams and other videos
  (Analytics, dimension creatorContentType; if YouTube refuses it, the rest still stands),
- each published YouTube Piece's views, likes and comments, matched through its address.

Facts read on 19 November 2026 from developers.google.com: the loopback redirect and PKCE
for desktop apps; creatorContentType with the values SHORTS, LIVE_STREAM, VIDEO_ON_DEMAND,
STORY and UNSPECIFIED; the rule that data whose authorisation cannot be verified is deleted
within 30 days (rudcon.stats.store.purge_unverified).
"""

from __future__ import annotations

import base64
import hashlib
import json
import logging
import os
import re
import secrets
import time
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

import httpx2 as httpx

from rudcon.config import get_settings
from rudcon.errors import RudconError
from rudcon.stats.store import Reading

log = logging.getLogger("rudcon.youtube")

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
DATA_API = "https://www.googleapis.com/youtube/v3"
ANALYTICS_URL = "https://youtubeanalytics.googleapis.com/v2/reports"
SCOPES = (
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
)
CALLBACK_PATH = "/connect/youtube/callback"
PENDING_SECONDS = 600  # a sign-in has ten minutes to come back
HISTORY_DAYS = 90
TIMEOUT = 30.0

# Tests replace this with a stand-in for Google.
TRANSPORT: httpx.AsyncBaseTransport | None = None

# state -> (PKCE verifier, when it was made, the redirect address used). In memory only: a
# sign-in interrupted by a restart is simply started again.
_PENDING: dict[str, tuple[str, float, str]] = {}

VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")


class YouTubeError(RudconError):
    """YouTube could not be read. The message says why and what to do."""

    code = "youtube"
    status = 502


# ── The sign-in ───────────────────────────────────────────────────────────────────────


def token_file() -> Path:
    return get_settings().connections_dir / "youtube.json"


def read_token() -> dict | None:
    try:
        data = json.loads(token_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and data.get("refresh_token") else None


def _write_token(data: dict) -> None:
    path = token_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    temporary = path.with_suffix(".tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        json.dump(data, handle)
    os.replace(temporary, path)


def forget_token() -> None:
    token_file().unlink(missing_ok=True)


def redirect_uri() -> str:
    return f"http://127.0.0.1:{get_settings().port}{CALLBACK_PATH}"


def _not_set_up() -> YouTubeError:
    return YouTubeError(
        "YouTube is not set up: put the Google sign-in client's ID and secret into .env "
        "(RUDCON_GOOGLE_CLIENT_ID and RUDCON_GOOGLE_CLIENT_SECRET) and start Rudcon again. "
        "The user guide walks through it.",
        code="not_set_up",
        status=409,
    )


def sign_in_address() -> str:
    """Where to send the Author to sign in with Google."""
    settings = get_settings()
    if not settings.google_configured:
        raise _not_set_up()
    now = time.time()
    for state, (_v, made, _r) in list(_PENDING.items()):
        if now - made > PENDING_SECONDS:
            del _PENDING[state]
    state = secrets.token_urlsafe(24)
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
    redirect = redirect_uri()
    _PENDING[state] = (verifier, now, redirect)
    query = {
        "client_id": settings.google_client_id.strip(),
        "redirect_uri": redirect,
        "response_type": "code",
        "scope": " ".join(SCOPES),
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
        "code_challenge": challenge.decode().rstrip("="),
        "code_challenge_method": "S256",
    }
    return f"{AUTH_URL}?{urlencode(query)}"


async def _post_token(form: dict) -> dict:
    settings = get_settings()
    form = {
        **form,
        "client_id": settings.google_client_id.strip(),
        "client_secret": settings.google_client_secret.get_secret_value().strip(),
    }
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT, transport=TRANSPORT) as client:
            response = await client.post(TOKEN_URL, data=form)
    except httpx.HTTPError as error:
        raise YouTubeError(
            f"Google's sign-in could not be reached ({type(error).__name__}). Check the "
            "connection to the internet and try again.",
            retry=True,
        ) from error
    try:
        body = response.json()
    except ValueError:
        body = {}
    if response.status_code == 200 and isinstance(body, dict):
        return body
    reason = body.get("error") if isinstance(body, dict) else ""
    if reason == "invalid_grant":
        raise YouTubeError(
            "Google no longer accepts Rudcon's access to YouTube: it was withdrawn, or it "
            "expired. Connect again.",
            code="reconnect",
            status=409,
        )
    if reason in ("invalid_client", "unauthorized_client"):
        raise YouTubeError(
            "Google refused the sign-in client in .env. Check RUDCON_GOOGLE_CLIENT_ID and "
            'RUDCON_GOOGLE_CLIENT_SECRET, and that the client is of the kind "Desktop app".',
            code="bad_client",
            status=409,
        )
    raise YouTubeError(
        f"Google's sign-in answered with an error (HTTP {response.status_code}).",
        retry=response.status_code >= 500,
    )


def started_here(state: str) -> bool:
    """Whether this Rudcon started the sign-in that `state` names, even one that ran out
    of time. Anyone can open the callback address; only a sign-in started here may change
    what the YouTube Connection says."""
    return bool(state) and state in _PENDING


def drop_sign_in(state: str) -> None:
    """A sign-in that came back cancelled is over."""
    _PENDING.pop(state, None)


async def finish_sign_in(state: str, code: str) -> None:
    """Take the code Google sent back, and keep the refresh token."""
    pending = _PENDING.pop(state, None)
    if pending is None or time.time() - pending[1] > PENDING_SECONDS:
        raise YouTubeError(
            "That sign-in was started too long ago, or not by this Rudcon. Connect again.",
            code="expired",
            status=400,
        )
    verifier, _made, redirect = pending
    body = await _post_token(
        {
            "grant_type": "authorization_code",
            "code": code,
            "code_verifier": verifier,
            "redirect_uri": redirect,
        }
    )
    refresh = body.get("refresh_token")
    if not isinstance(refresh, str) or not refresh:
        raise YouTubeError(
            "Google signed you in but gave Rudcon no lasting access. Connect again; if it "
            "happens twice, remove Rudcon at myaccount.google.com/permissions first.",
            code="no_refresh_token",
        )
    granted = set(str(body.get("scope", "")).split())
    if not set(SCOPES) <= granted:
        raise YouTubeError(
            "Rudcon needs both read-only permissions: your YouTube account and its "
            "analytics. Connect again and tick both.",
            code="missing_scope",
            status=400,
        )
    _write_token({"refresh_token": refresh, "scope": body.get("scope", "")})


async def revoke() -> None:
    """Withdraw Rudcon's access at Google, as far as Google answers, and forget it."""
    token = read_token()
    forget_token()
    if token is None:
        return
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT, transport=TRANSPORT) as client:
            await client.post(REVOKE_URL, data={"token": token["refresh_token"]})
    except httpx.HTTPError:
        log.info("Google did not answer the withdrawal; the access was forgotten here")


async def _access_token() -> str:
    if not get_settings().google_configured:
        raise _not_set_up()
    token = read_token()
    if token is None:
        raise YouTubeError("YouTube is not connected.", code="not_connected", status=409)
    body = await _post_token(
        {"grant_type": "refresh_token", "refresh_token": token["refresh_token"]}
    )
    access = body.get("access_token")
    if not isinstance(access, str) or not access:
        raise YouTubeError("Google's sign-in answered without access. Try again.", retry=True)
    return access


# ── Reading ───────────────────────────────────────────────────────────────────────────


def video_id(url: str) -> str | None:
    """The video an address points to: youtu.be/ID, /shorts/ID, /live/ID, /watch?v=ID."""
    parts = urlsplit(url.strip())
    host = (parts.hostname or "").lower()
    path = [segment for segment in parts.path.split("/") if segment]
    found = None
    if host == "youtu.be" or host.endswith(".youtu.be"):
        found = path[0] if path else None
    elif host == "youtube.com" or host.endswith(".youtube.com"):
        if path and path[0] in ("shorts", "live", "embed") and len(path) > 1:
            found = path[1]
        elif path[:1] == ["watch"]:
            found = (parse_qs(parts.query).get("v") or [None])[0]
    return found if found and VIDEO_ID.match(found) else None


class _Reader:
    def __init__(self, client: httpx.AsyncClient, access: str) -> None:
        self.client = client
        self.headers = {"Authorization": f"Bearer {access}"}

    async def get(self, url: str, params: dict) -> dict:
        try:
            response = await self.client.get(url, params=params, headers=self.headers)
        except httpx.HTTPError as error:
            raise YouTubeError(
                f"YouTube could not be reached ({type(error).__name__}). Try again.", retry=True
            ) from error
        try:
            body = response.json()
        except ValueError:
            body = {}
        if response.status_code == 200 and isinstance(body, dict):
            return body
        reasons = {
            item.get("reason")
            for item in (body.get("error", {}) or {}).get("errors", []) or []
            if isinstance(item, dict)
        } if isinstance(body, dict) else set()  # fmt: skip
        if "quotaExceeded" in reasons or "dailyLimitExceeded" in reasons:
            raise YouTubeError("YouTube's daily allowance for this project is used up. "
                               "Rudcon tries again tomorrow.", code="quota")  # fmt: skip
        if response.status_code in (401, 403):
            raise YouTubeError(
                "YouTube refused the request. Check that the YouTube Data API and the "
                "YouTube Analytics API are both enabled in the Google Cloud project, then "
                "connect again.",
                code="refused",
                status=409,
            )
        raise YouTubeError(
            f"YouTube answered with an error (HTTP {response.status_code}).",
            retry=response.status_code >= 500,
        )


def _int(value) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


async def read(videos: dict[int, str], today: date | None = None) -> Reading:
    """Everything one refresh reads. `videos` maps published Pieces to their addresses."""
    access = await _access_token()
    today = today or date.today()
    async with httpx.AsyncClient(timeout=TIMEOUT, transport=TRANSPORT) as client:
        reader = _Reader(client, access)
        channels = await reader.get(
            f"{DATA_API}/channels", {"part": "snippet,statistics", "mine": "true"}
        )
        items = channels.get("items") or []
        if not items:
            raise YouTubeError(
                "This Google account has no YouTube channel. Connect with the account that "
                "owns your channel.",
                code="no_channel",
                status=409,
            )
        channel = items[0]
        statistics = channel.get("statistics") or {}
        hidden = bool(statistics.get("hiddenSubscriberCount"))
        details: dict = {
            "title": (channel.get("snippet") or {}).get("title", ""),
            "total_views": _int(statistics.get("viewCount")),
            "videos": _int(statistics.get("videoCount")),
            "subscribers_hidden": hidden,
        }

        start = today - timedelta(days=HISTORY_DAYS)
        report = await reader.get(
            ANALYTICS_URL,
            {
                "ids": "channel==MINE",
                "startDate": start.isoformat(),
                "endDate": today.isoformat(),
                "metrics": "views,subscribersGained,subscribersLost",
                "dimensions": "day",
                "sort": "day",
            },
        )
        days = []
        for row in report.get("rows") or []:
            try:
                day = date.fromisoformat(str(row[0]))
                days.append((day, int(row[1]), int(row[2]) - int(row[3])))
            except (ValueError, TypeError, IndexError):
                continue

        try:
            split = await reader.get(
                ANALYTICS_URL,
                {
                    "ids": "channel==MINE",
                    "startDate": (today - timedelta(days=27)).isoformat(),
                    "endDate": today.isoformat(),
                    "metrics": "views",
                    "dimensions": "creatorContentType",
                },
            )
            kinds = {str(row[0]): _int(row[1]) or 0 for row in split.get("rows") or []}
            details["split"] = {
                "shorts": kinds.get("SHORTS", 0),
                "livestreams": kinds.get("LIVE_STREAM", 0),
                "other": sum(v for k, v in kinds.items() if k not in ("SHORTS", "LIVE_STREAM")),
            }
        except YouTubeError as error:
            log.info("YouTube gave no split into Shorts and Livestreams: %s", error.message)
            details["split"] = None

        by_video: dict[str, list[int]] = {}
        for piece_id, url in videos.items():
            found = video_id(url)
            if found:
                by_video.setdefault(found, []).append(piece_id)
        pieces: dict[int, dict] = {}
        ids = list(by_video)
        for start_at in range(0, len(ids), 50):
            answer = await reader.get(
                f"{DATA_API}/videos",
                {"part": "statistics", "id": ",".join(ids[start_at : start_at + 50])},
            )
            for item in answer.get("items") or []:
                numbers = item.get("statistics") or {}
                for piece_id in by_video.get(str(item.get("id")), []):
                    pieces[piece_id] = {
                        "views": _int(numbers.get("viewCount")),
                        "likes": _int(numbers.get("likeCount")),
                        "comments": _int(numbers.get("commentCount")),
                    }

    return Reading(
        account=details["title"],
        audience=None if hidden else _int(statistics.get("subscriberCount")),
        details=details,
        days=days,
        pieces=pieces,
    )
