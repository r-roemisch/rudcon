"""The fetch door: what it lets through and what it refuses. Lifted from the first Rudcon."""

from __future__ import annotations

import httpx2 as httpx
import pytest

from rudcon.knowledge.fetch import FetchDoor, FetchError, is_public_address


@pytest.mark.parametrize(
    ("address", "public"),
    [
        ("8.8.8.8", True),
        ("2606:4700:4700::1111", True),
        ("127.0.0.1", False),
        ("10.1.2.3", False),
        ("192.168.1.1", False),
        ("169.254.169.254", False),  # cloud metadata
        ("100.64.0.1", False),  # carrier-grade NAT
        ("0.0.0.0", False),
        ("::1", False),
        ("fe80::1", False),
        ("::ffff:127.0.0.1", False),  # this machine, hidden in an IPv6 address
        ("224.0.0.1", False),
        ("not-an-address", False),
    ],
)
def test_is_public_address(address, public):
    assert is_public_address(address) is public


async def test_returns_body_and_final_address(web, door):
    web.add("https://blog.example/post", b"hello", **{"content-type": "text/plain; charset=utf-8"})
    fetched = await door.get("https://blog.example/post")
    assert fetched.text() == "hello"
    assert fetched.url == "https://blog.example/post"
    assert fetched.media_type == "text/plain"


@pytest.mark.parametrize(
    "url",
    ["file:///etc/passwd", "ftp://blog.example/x", "gopher://blog.example/", "javascript:alert(1)"],
)
async def test_refuses_other_schemes(door, web, url):
    with pytest.raises(FetchError) as caught:
        await door.get(url)
    assert caught.value.reason in ("scheme", "address")
    assert web.requests == []


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1:8000/api/health",
        "http://10.0.0.1/",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]/",
        "http://0.0.0.0/",
    ],
)
async def test_refuses_addresses_on_this_machine_or_a_private_network(door, web, url):
    with pytest.raises(FetchError) as caught:
        await door.get(url)
    assert caught.value.reason == "address"
    assert "public web pages" in str(caught.value)
    assert web.requests == []  # refused before any request was sent


async def test_refuses_a_name_that_resolves_to_a_private_address(door, web):
    web.private_hosts.add("intranet.example")
    web.add("http://intranet.example/", b"secret")
    with pytest.raises(FetchError) as caught:
        await door.get("http://intranet.example/")
    assert caught.value.reason == "address"
    assert web.requests == []


async def test_refuses_when_any_resolved_address_is_private(web):
    async def mixed(host, port):
        return ["93.184.216.34", "10.0.0.5"]

    door = FetchDoor(
        max_bytes=1000, timeout=5, max_redirects=1, transport=web.transport, resolver=mixed
    )
    with pytest.raises(FetchError):
        await door.get("http://rebind.example/")


async def test_refuses_credentials_in_the_address(door):
    with pytest.raises(FetchError) as caught:
        await door.get("https://user:pass@blog.example/post")
    assert caught.value.reason == "address"


async def test_a_redirect_to_a_private_address_is_refused(door, web):
    web.private_hosts.add("intranet.example")
    web.add("https://blog.example/post", status=302, location="http://intranet.example/secret")
    web.add("http://intranet.example/secret", b"secret")
    with pytest.raises(FetchError) as caught:
        await door.get("https://blog.example/post")
    assert caught.value.reason == "address"
    assert web.requests == ["https://blog.example/post"]


async def test_follows_public_redirects_and_gives_up_on_a_loop(door, web):
    web.add("https://blog.example/a", status=301, location="/b")
    web.add("https://blog.example/b", b"moved here")
    assert (await door.get("https://blog.example/a")).url == "https://blog.example/b"

    web.add("https://loop.example/", status=302, location="https://loop.example/")
    with pytest.raises(FetchError) as caught:
        await door.get("https://loop.example/")
    assert caught.value.reason == "redirects"


async def test_stops_reading_an_oversized_body(door, web):
    web.add("https://big.example/declared", b"x" * 300_000)
    with pytest.raises(FetchError) as caught:
        await door.get("https://big.example/declared")
    assert caught.value.reason == "too_large"

    def undeclared(request: httpx.Request) -> httpx.Response:
        async def chunks():
            for _ in range(30):
                yield b"x" * 10_000

        return httpx.Response(200, content=chunks())

    web.pages["https://big.example/stream"] = undeclared
    with pytest.raises(FetchError) as caught:
        await door.get("https://big.example/stream")
    assert caught.value.reason == "too_large"


async def test_reports_error_statuses_and_timeouts(door, web):
    with pytest.raises(FetchError) as caught:
        await door.get("https://blog.example/missing")
    assert caught.value.reason == "status"
    assert "404" in str(caught.value)

    def slow(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("too slow", request=request)

    web.pages["https://slow.example/"] = slow
    with pytest.raises(FetchError) as caught:
        await door.get("https://slow.example/")
    assert caught.value.reason == "timeout"
