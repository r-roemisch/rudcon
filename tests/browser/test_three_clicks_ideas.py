"""Three clicks to move on (docs/SPEC.md, rule 10 in section 2 and section 4.9), for the
moves that bring an Idea to Deciding. Every press counts: a button, a link, a tick-box, a
row, a sidebar entry. Typing does not, and neither does Enter or waiting for a Model. Each
move starts on the Start page, so opening its screen from the sidebar counts too; a move that
takes more than three presses fails. Run with `uv run pytest -m browser`."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

from tests.browser.clicks_record import record

pytestmark = pytest.mark.browser

SHADOW = "Shadow AI"  # on Ideas

# Counts every press of the mouse button in the page, kept across moves between screens.
COUNTER = """
document.addEventListener("mousedown", (event) => {
  if (event.isTrusted) {
    const pressed = Number(sessionStorage.getItem("rudcon-clicks") || "0");
    sessionStorage.setItem("rudcon-clicks", String(pressed + 1));
  }
}, true);
"""


class Clicks:
    """The presses since `start`, counted by the page itself, so none goes uncounted."""

    def __init__(self, page: Page) -> None:
        self.page = page
        page.add_init_script(COUNTER)

    def start(self) -> None:
        self.page.evaluate("() => sessionStorage.setItem('rudcon-clicks', '0')")

    @property
    def count(self) -> int:
        return int(self.page.evaluate("() => sessionStorage.getItem('rudcon-clicks') || '0'"))

    def at_most(self, limit: int, *, move: str) -> None:
        count = self.count
        record(move, count, limit)
        assert count <= limit, f"the move took {count} clicks, more than {limit}"


@pytest.fixture
def clicks(page) -> Clicks:
    return Clicks(page)


def _sidebar(page: Page, screen: str):
    return page.locator("#sidebar").get_by_role("link", name=screen, exact=True)


def _opened_on_deciding(page: Page, rudcon, number: int, title: str) -> None:
    expect(page).to_have_url(f"{rudcon.base}/deciding/{number}")
    expect(page.locator(".deciding-idea-title")).to_have_text(title)


def test_the_counter_counts_every_click_and_no_typing(page, clicks):
    page.goto("/ideas")
    clicks.start()
    page.locator(".capture-input").fill("Typed, not clicked")
    page.locator(".capture-input").press("Enter")
    assert clicks.count == 0
    _sidebar(page, "Archive").click()
    _sidebar(page, "Ideas").click()
    assert clicks.count == 2


def test_a_suggestion_becomes_an_idea_in_three_clicks_from_inspiration(page, rudcon, clicks):
    page.goto("/")
    clicks.start()
    _sidebar(page, "Inspiration").click()
    row = page.locator(".suggestion-row").first
    title = row.locator(".suggestion-row-title").inner_text()
    row.get_by_role("button", name="Accept", exact=True).click()
    expect(page.locator(".decide-now")).to_contain_text("Added to Ideas")
    on_ideas = rudcon.api("GET", "/api/ideas?status=open&stage=new").json()["ideas"]
    assert title in [idea["title"] for idea in on_ideas]
    clicks.at_most(3, move="1. A Suggestion becomes an Idea")


def test_a_suggestion_just_accepted_is_opened_on_deciding_in_three_clicks(page, rudcon, clicks):
    page.goto("/")
    clicks.start()
    _sidebar(page, "Inspiration").click()
    row = page.locator(".suggestion-row").first
    title = row.locator(".suggestion-row-title").inner_text()
    row.get_by_role("button", name="Accept", exact=True).click()
    page.get_by_role("button", name="Decide on this now", exact=True).click()
    number = rudcon.idea(title)
    _opened_on_deciding(page, rudcon, number, title)
    clicks.at_most(3, move="2. An Idea is opened on Deciding: a Suggestion just accepted")


def test_an_idea_is_opened_on_deciding_from_ideas_in_three_clicks(page, rudcon, clicks):
    number = rudcon.idea(SHADOW)
    title = rudcon.api("GET", f"/api/ideas/{number}").json()["title"]
    page.goto("/")
    clicks.start()
    _sidebar(page, "Ideas").click()
    page.locator(".idea-head", has_text=SHADOW).click()
    page.get_by_role("button", name="Decide on this", exact=True).click()
    _opened_on_deciding(page, rudcon, number, title)
    clicks.at_most(3, move="2. An Idea is opened on Deciding: from Ideas")


def test_an_idea_just_captured_is_opened_on_deciding_in_three_clicks(page, rudcon, clicks):
    title = "Why prompt filters fail quietly"
    page.goto("/")
    clicks.start()
    _sidebar(page, "Ideas").click()
    page.locator(".capture-input").fill(title)
    page.locator(".capture-input").press("Enter")
    expect(page.locator(".decide-now")).to_contain_text(f"Captured “{title}”")
    page.get_by_role("button", name="Decide on this now", exact=True).click()
    _opened_on_deciding(page, rudcon, rudcon.idea(title), title)
    clicks.at_most(3, move="2. An Idea is opened on Deciding: an Idea just captured")
