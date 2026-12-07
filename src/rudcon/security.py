"""Rudcon answers only on this machine, and only to its own screens.

Rudcon has no login, so two things keep others out (docs/SPEC.md, section 10):

- It listens on 127.0.0.1 only (rudcon.cli refuses anything else), and every request
  must name this machine in its Host header. That defeats a website that tricks the
  browser into reaching Rudcon under a name of its own (DNS rebinding).
- A request to the API from another website is refused. Browsers say where a request
  comes from (Sec-Fetch-Site, Origin); requests from other websites are turned away,
  so a page elsewhere cannot make the Author's browser act in Rudcon.

Every response also tells the browser not to show Rudcon inside another site's frame and
to load nothing from elsewhere.
"""

from __future__ import annotations

import json

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from rudcon.errors import error_body

LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
VITE_DEV_PORT = 5173

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; font-src 'self'; connect-src 'self'; object-src 'none'; "
        "base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
    ),
}


def host_name(host_header: str) -> str:
    """The name in a Host header, without its port: "[::1]:8000" -> "::1"."""
    host = host_header.strip().lower()
    if host.startswith("["):
        return host[1 : host.find("]")] if "]" in host else host
    return host.rsplit(":", 1)[0] if host.count(":") == 1 else host


def allowed_origins(port: int, *, dev: bool) -> frozenset[str]:
    """The addresses Rudcon's own screens are served from."""
    ports = [port, VITE_DEV_PORT] if dev else [port]
    return frozenset(
        f"http://{host}:{p}" for host in ("127.0.0.1", "localhost", "[::1]") for p in ports
    )


class LocalOnly:
    """Pure ASGI middleware: refuses foreign hosts and cross-site API requests, and adds
    the security headers to every response."""

    def __init__(self, app: ASGIApp, *, origins: frozenset[str]) -> None:
        self.app = app
        self.origins = origins

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        refusal = self._refusal(scope, headers)
        if refusal is not None:
            status, code, message = refusal
            if scope["type"] == "websocket":
                await send({"type": "websocket.close", "code": 1008})
                return
            await _send_json(send, status, error_body(code, message))
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                response_headers = MutableHeaders(scope=message)
                for name, value in SECURITY_HEADERS.items():
                    response_headers.setdefault(name, value)
            await send(message)

        await self.app(scope, receive, send_with_headers)

    def _refusal(self, scope: Scope, headers: Headers) -> tuple[int, str, str] | None:
        if host_name(headers.get("host", "")) not in LOCAL_HOSTS:
            return (
                400,
                "foreign_host",
                "Rudcon only answers on this machine. Open it at http://127.0.0.1.",
            )
        if not scope["path"].startswith("/api"):
            # Pages may be opened from a link anywhere; they hold nothing until the API
            # answers them.
            return None
        if headers.get("sec-fetch-site") == "cross-site":
            return 403, "cross_site", "Rudcon refuses requests that come from other websites."
        origin = headers.get("origin")
        method = scope.get("method", "GET")
        if method not in SAFE_METHODS and origin is not None and origin not in self.origins:
            return 403, "cross_site", "Rudcon refuses requests that come from other websites."
        return None


async def _send_json(send: Send, status: int, body: dict) -> None:
    payload = json.dumps(body).encode()
    headers = [
        (b"content-type", b"application/json"),
        (b"content-length", str(len(payload)).encode()),
        *((name.lower().encode(), value.encode()) for name, value in SECURITY_HEADERS.items()),
    ]
    await send({"type": "http.response.start", "status": status, "headers": headers})
    await send({"type": "http.response.body", "body": payload})
