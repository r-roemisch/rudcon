"""The fetch door: the only way Rudcon reads anything from the web for the Knowledge base.

Lifted from the first Rudcon. It allows http and https only, refuses any address that is
not publicly routable (this machine, private networks, link-local and cloud metadata
addresses), connects to the very address it vetted rather than resolving the name a second
time, follows redirects itself so each hop is checked, and caps size and time
(docs/SPEC.md, section 10).
"""

from __future__ import annotations

import asyncio
import ipaddress
import socket
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit

import httpx2 as httpx

from rudcon.config import get_settings

# A generic identity: nothing about the Author or the project.
USER_AGENT = "Mozilla/5.0 (compatible; Rudcon/0.2; self-hosted reader)"

ACCEPT = "text/html,application/xhtml+xml,application/pdf,text/plain;q=0.9,*/*;q=0.5"

Resolver = Callable[[str, int], Awaitable[list[str]]]


class FetchError(Exception):
    """A fetch the door refused or could not complete. The message is for the Author;
    `reason` is a stable short code."""

    def __init__(self, reason: str, message: str) -> None:
        super().__init__(message)
        self.reason = reason


@dataclass(slots=True)
class Fetched:
    url: str  # the final address, after redirects
    status: int
    content_type: str
    body: bytes

    @property
    def media_type(self) -> str:
        return self.content_type.split(";")[0].strip().lower()

    def text(self) -> str:
        charset = "utf-8"
        for part in self.content_type.split(";")[1:]:
            key, _, value = part.strip().partition("=")
            if key.lower() == "charset" and value:
                charset = value.strip("\"'")
        try:
            return self.body.decode(charset, errors="replace")
        except (LookupError, ValueError):  # an unknown codec, or one that is no text codec
            return self.body.decode("utf-8", errors="replace")


def _private(host: str) -> str:
    return f"{host} is on this machine or a private network. Rudcon only reads public web pages."


def is_public_address(address: str) -> bool:
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return ip.is_global and not ip.is_multicast


async def _system_resolver(host: str, port: int) -> list[str]:
    loop = asyncio.get_running_loop()
    try:
        infos = await loop.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror:
        return []
    return [info[4][0] for info in infos]


class FetchDoor:
    def __init__(
        self,
        *,
        max_bytes: int,
        timeout: float,
        max_redirects: int,
        transport: httpx.AsyncBaseTransport | None = None,
        resolver: Resolver | None = None,
    ) -> None:
        self.max_bytes = max_bytes
        self.timeout = timeout
        self.max_redirects = max_redirects
        self._transport = transport
        self._resolver = resolver or _system_resolver

    async def get(self, url: str) -> Fetched:
        """Fetch one address. The per-read timeout is backed by a deadline for the whole
        fetch, redirects included, so a server that trickles bytes cannot hold it open."""
        total = self.timeout * 3
        try:
            async with asyncio.timeout(total):
                return await self._get(url.strip())
        except TimeoutError as exc:
            raise FetchError(
                "timeout", f"Reading the page took longer than {total:.0f} seconds."
            ) from exc

    async def _get(self, url: str) -> Fetched:
        current = url
        for _hop in range(self.max_redirects + 1):
            host, address = await self._check_address(current)
            parts = urlsplit(current)
            # Connect to the very address that was just vetted, not to whatever the name
            # resolves to a moment later (DNS rebinding). The Host header and, for https,
            # the certificate check still use the name.
            literal = f"[{address}]" if ":" in address else address
            pinned = parts._replace(
                netloc=literal + (f":{parts.port}" if parts.port else "")
            ).geturl()
            headers = {
                "User-Agent": USER_AGENT,
                "Accept": ACCEPT,
                "Host": parts.netloc,
            }
            extensions = {"sni_hostname": host} if parts.scheme == "https" else {}
            try:
                # A new client for every hop: a kept-alive connection must never be reused
                # for another host name on the same address.
                async with (
                    httpx.AsyncClient(
                        timeout=self.timeout,
                        transport=self._transport,
                        follow_redirects=False,
                        trust_env=False,  # no proxy or .netrc surprises
                    ) as client,
                    client.stream("GET", pinned, headers=headers, extensions=extensions) as resp,
                ):
                    self._check_peer(resp, host)
                    if resp.status_code in (301, 302, 303, 307, 308):
                        location = resp.headers.get("location")
                        if not location:
                            raise FetchError("status", f"{host} redirected to nowhere.")
                        current = urljoin(current, location)
                        continue
                    if resp.status_code >= 400:
                        raise FetchError(
                            "status", f"{host} answered with an error (HTTP {resp.status_code})."
                        )
                    return Fetched(
                        url=current,
                        status=resp.status_code,
                        content_type=resp.headers.get("content-type", ""),
                        body=await self._read_capped(resp, host),
                    )
            except httpx.TimeoutException as exc:
                raise FetchError(
                    "timeout", f"{host} did not answer within {self.timeout:.0f} seconds."
                ) from exc
            except httpx.InvalidURL as exc:
                raise FetchError("address", "That is not a valid web address.") from exc
            except httpx.HTTPError as exc:
                raise FetchError(
                    "network", f"{host} could not be reached ({type(exc).__name__})."
                ) from exc
        raise FetchError("redirects", f"The page redirected more than {self.max_redirects} times.")

    async def _check_address(self, url: str) -> tuple[str, str]:
        """Refuse anything but http(s) to a public address. Returns the host name and the
        vetted address to connect to."""
        try:
            parts = urlsplit(url)
            port = parts.port
        except ValueError as exc:
            raise FetchError("address", "That is not a valid web address.") from exc
        if parts.scheme not in ("http", "https"):
            raise FetchError(
                "scheme", "Only web addresses starting with http or https can be read."
            )
        host = parts.hostname
        if not host:
            raise FetchError("address", "That web address has no host name.")
        if parts.username or parts.password:
            raise FetchError("address", "Web addresses with a user name or password are refused.")
        port = port or (443 if parts.scheme == "https" else 80)
        try:
            ipaddress.ip_address(host)
            addresses = [host]
        except ValueError:
            addresses = await self._resolver(host, port)
        if not addresses:
            raise FetchError("address", f"{host} could not be found.")
        if not all(is_public_address(a) for a in addresses):
            raise FetchError(
                "address",
                _private(host),
            )
        return host, addresses[0]

    @staticmethod
    def _check_peer(resp: httpx.Response, host: str) -> None:
        """Check the address actually connected to, which closes the DNS rebinding gap."""
        stream = resp.extensions.get("network_stream")
        if stream is None:  # a test transport
            return
        peer = stream.get_extra_info("server_addr")
        if peer and not is_public_address(str(peer[0])):
            raise FetchError(
                "address",
                _private(host),
            )

    async def _read_capped(self, resp: httpx.Response, host: str) -> bytes:
        too_large = FetchError(
            "too_large",
            f"{host} sent more than {self.max_bytes // 1_000_000} MB; reading stopped.",
        )
        declared = resp.headers.get("content-length", "")
        if declared.isdigit() and int(declared) > self.max_bytes:
            raise too_large
        chunks: list[bytes] = []
        size = 0
        async for chunk in resp.aiter_bytes():
            size += len(chunk)
            if size > self.max_bytes:
                raise too_large
            chunks.append(chunk)
        return b"".join(chunks)


def get_door() -> FetchDoor:
    """FastAPI dependency. Tests replace it with a door on a fake web."""
    settings = get_settings()
    return FetchDoor(
        max_bytes=settings.fetch_max_bytes,
        timeout=settings.fetch_timeout,
        max_redirects=settings.fetch_max_redirects,
    )
