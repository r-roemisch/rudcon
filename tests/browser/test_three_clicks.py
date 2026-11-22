"""Three clicks to move on (docs/SPEC.md, section 2, rule 10, and section 4.9): once the work
at one stage is done, the next stage is at most three clicks away. Each test counts the
presses of one move in a real browser and fails above three. Every press counts: a button,
a link, a tick-box, opening a row, a second press that confirms. Typing and waiting for a
Model do not. Run with `uv run pytest -m browser`."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

from tests.browser.clicks_record import record

pytestmark = pytest.mark.browser

MOST = 3
RED_TEAM = "Red-teaming a support bot"  # finished Core text; an approved Livestream
VENDOR = "What your AI vendor should tell you"  # a Core text in work
EXTENSIONS = "Are AI browser extensions"  # on Deciding


class Presses:
    """Counts every press in the page, whatever it lands on, from `start()` on. A press is a
    pointer going down, so typing never counts, and a press that also ticks a box counts
    once. The count is kept in the tab's session storage, so a full page load keeps it."""

    KEY = "rudcon-presses"

    def __init__(self, page: Page) -> None:
        self.page = page
        page.add_init_script(f"""
            addEventListener("pointerdown", (event) => {{
                if (!event.isTrusted) return;
                const now = Number(sessionStorage.getItem("{self.KEY}") || 0);
                sessionStorage.setItem("{self.KEY}", String(now + 1));
            }}, true);
        """)

    def start(self) -> None:
        self.page.evaluate(f'sessionStorage.setItem("{self.KEY}", "0")')

    @property
    def count(self) -> int:
        return int(self.page.evaluate(f'Number(sessionStorage.getItem("{self.KEY}") || 0)'))

    def at_most(self, most: int = MOST, *, move: str) -> None:
        count = self.count
        record(move, count, most)
        assert 0 < count <= most, f"{count} presses; at most {most} are allowed"


def _button(page: Page, name: str):
    return page.get_by_role("button", name=name, exact=True)


def _send_once_before(rudcon, *targets: tuple[str, str]) -> None:
    """Send another finished Core text to these Formats, so they come ticked next time."""
    body = {"targets": [{"channel": c, "format": f} for c, f in targets]}
    assert rudcon.api("POST", f"/api/ideas/{rudcon.idea(RED_TEAM)}/pieces", body).status_code == 201


def test_go_on_deciding_opens_the_core_text(page, rudcon):
    presses = Presses(page)
    number = rudcon.idea(EXTENSIONS)
    page.goto(f"/deciding/{number}")
    presses.start()
    _button(page, "Go: write the Core text").click()
    expect(page).to_have_url(f"{rudcon.base}/workshop/{number}")
    expect(page.get_by_role("textbox", name="Core text", exact=True)).to_be_visible()
    presses.at_most(move="3. Go opens the Core text")


def test_a_finished_core_text_is_sent_to_the_formats_ticked_last_time(page, rudcon):
    presses = Presses(page)
    _send_once_before(rudcon, ("x", "x_post"), ("linkedin", "linkedin_post"))
    number = rudcon.idea(VENDOR)
    page.goto(f"/workshop/{number}")
    presses.start()
    _button(page, "Finish the Core text").click()
    expect(page.locator(".verdict")).to_be_visible()  # the Verdict is seen in between
    _button(page, "Send to 2 Formats").click()
    expect(page.get_by_role("link", name="Open the first Piece")).to_be_visible()
    presses.at_most(2, move="4. The finished Core text is sent to Channels")
    pieces = rudcon.api("GET", f"/api/ideas/{number}/core-text").json()["pieces"]
    assert sorted(p["format"] for p in pieces) == ["linkedin_post", "x_post"]


def test_a_piece_is_approved_and_marked_published_then_the_next_one_opens(page, rudcon):
    presses = Presses(page)
    _send_once_before(rudcon, ("x", "x_post"))
    number = rudcon.idea(VENDOR)
    rudcon.api("POST", f"/api/ideas/{number}/core-text/finish")
    page.goto(f"/workshop/{number}")
    _button(page, "Send to 1 Format").click()

    # A Piece is approved: the button after Send, then Approve once the draft is in.
    presses.start()
    page.get_by_role("link", name="Open the first Piece").click()
    approve = _button(page, "Approve")
    expect(approve).to_be_enabled()
    approve.click()
    expect(page.get_by_label("Where it is published")).to_be_visible()
    presses.at_most(move="5. A Piece is approved")
    piece = page.url.rsplit("/", 1)[1]

    # An approved Piece is marked published: the address is typed, which does not count.
    presses.start()
    page.get_by_label("Where it is published").fill("https://x.com/someone/status/42")
    _button(page, "Mark published").click()
    expect(page.get_by_role("status").filter(has_text="It is in the Archive")).to_be_visible()
    presses.at_most(1, move="6. An approved Piece is marked published")
    assert rudcon.api("GET", f"/api/pieces/{piece}").json()["status"] == "published"

    # From the published Piece to the next one waiting.
    presses.start()
    page.get_by_role("link", name="Next Piece:").click()
    expect(page).not_to_have_url(f"{rudcon.base}/channels/x/pieces/{piece}")
    expect(page.get_by_role("navigation", name="Pieces waiting")).to_be_visible()
    presses.at_most(1, move="Next Piece, after Mark published")


def test_an_approved_piece_waiting_for_hand_off_is_marked_published(page, rudcon):
    presses = Presses(page)
    waiting = rudcon.api("GET", "/api/channels/youtube").json()["waiting"]
    piece = next(p for p in waiting if p["idea_title"].startswith(RED_TEAM))
    page.goto(f"/channels/youtube/pieces/{piece['id']}")
    presses.start()
    page.get_by_label("Where it is published").fill("https://www.youtube.com/live/abc123")
    _button(page, "Mark published").click()
    expect(page.get_by_role("status").filter(has_text="It is in the Archive")).to_be_visible()
    presses.at_most(move="6. An approved Piece waiting for Hand-off is marked published")


def test_next_piece_goes_through_every_piece_waiting_across_the_channels(page, rudcon):
    presses = Presses(page)
    line = {
        p["id"]: p
        for channel in ("website", "x", "youtube", "linkedin")
        for kind in ("in_work", "waiting")
        for p in rudcon.api("GET", f"/api/channels/{channel}").json()[kind]
    }
    first = line[min(line)]
    page.goto(f"/channels/{first['channel']}/pieces/{first['id']}")
    nav = page.get_by_role("navigation", name="Pieces waiting")
    expect(nav).to_contain_text(f"of {len(line)} waiting")
    seen = set()
    for _ in line:
        here = page.url
        piece = line[int(here.rsplit("/", 1)[1])]
        seen.add(piece["id"])
        # The page shows this Piece, not the one before it.
        expect(page.locator(".piece-page h1")).to_contain_text(piece["format_name"])
        expect(page.locator(".piece-page h1")).to_contain_text(piece["idea_title"])
        presses.start()
        nav.get_by_role("link", name="Next Piece", exact=True).click()
        expect(page).not_to_have_url(here)
        presses.at_most(1, move="Next Piece, through every Piece waiting on every Channel")
    assert seen == set(line), "Next Piece went through every Piece waiting, on every Channel"
