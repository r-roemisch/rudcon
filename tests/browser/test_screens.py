"""The screens in a real browser, on Demo mode's sample data: every screen opens cleanly at
desktop and phone width, and what the review of the finished tool found broken stays fixed
(docs/PLAN.md, "After the build"). Run with `uv run pytest -m browser`."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

from tests.browser.conftest import INSERT
from tests.fakes import DRAFTS, OPTIONS

pytestmark = pytest.mark.browser

LEAKS = "Why AI agents leak data"  # finished Core text, a Council round, published Pieces
LEAKS_ANSWERS = 1  # its sample chat already holds one answer
CHEAPEST = "The cheapest fix for prompt injection"  # a LinkedIn Piece in draft
RED_TEAM = "Red-teaming a support bot"  # finished Core text, no LinkedIn Piece yet
CHECKLIST = "A one-page checklist"  # no Core text yet
VENDOR = "What your AI vendor should tell you"  # a Core text in work

SCREENS = [
    "/", "/ideas", "/workshop", "/channels/website", "/channels/x", "/channels/youtube",
    "/channels/linkedin", "/archive", "/models", "/knowledge", "/settings",
]  # fmt: skip


def _button(page: Page, name: str, within=None):
    return (within or page).get_by_role("button", name=name, exact=True)


def _idea(page: Page, rudcon, title_start: str):
    """Open a sample Idea on the Ideas screen; returns its number."""
    number = rudcon.idea(title_start)
    page.locator(".idea-head", has_text=title_start).click()
    expect(page.locator(f"#idea-note-{number}")).to_be_visible()
    return number


def _select(page: Page, start: int, end: int) -> None:
    page.locator("#core-text").evaluate(
        """(el, [start, end]) => {
            el.focus();
            el.setSelectionRange(start, end);
            el.dispatchEvent(new MouseEvent("mouseup", { bubbles: true }));
        }""",
        [start, end],
    )


def _send(page: Page, text: str) -> None:
    """Send a message in the chat beside the Core text."""
    chat = page.get_by_role("complementary", name="Chat")
    chat.get_by_role("textbox", name="Message", exact=True).fill(text)
    _button(page, "Send", chat).click()


# ── Every screen ──────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("width", [1440, 390])
def test_every_screen_opens_cleanly(page, rudcon, width):
    page.set_viewport_size({"width": width, "height": 900})
    for path in [*SCREENS, f"/workshop/{rudcon.idea(LEAKS)}"]:
        page.goto(path)
        expect(page.locator("h1")).to_be_visible()
        expect(page.locator("h1")).not_to_have_text("No such screen")
        page.wait_for_load_state("networkidle")
        assert page.locator(".notice-error").count() == 0, f"{path} shows an error"
        wide = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        assert wide <= 0, f"{path} is {wide}px wider than a {width}px window"


def test_the_archive_says_why_website_and_linkedin_pieces_have_no_numbers(page):
    page.goto("/archive")
    website = page.locator(".archive-piece[data-channel=website]").first
    expect(website).to_contain_text("No numbers: Rudcon has no Connection to Website.")
    linkedin = page.locator(".archive-piece[data-channel=linkedin]").first
    expect(linkedin).to_contain_text("No numbers: Rudcon has no Connection to LinkedIn.")
    x = page.locator(".archive-piece[data-channel=x]").first
    expect(x.locator(".archive-numbers")).not_to_contain_text("No numbers")


# ── Fix A1: the Models page's number fields ───────────────────────────────────────────


def test_the_models_page_takes_a_length_limit_of_4000_and_a_cap_with_cents(page):
    page.goto("/models")
    limit = page.locator(".task-settings").first.get_by_label("Length limit")
    limit.fill("4000")
    assert limit.evaluate("el => el.checkValidity()")
    cap = page.locator("#cap")
    cap.fill("12.5")
    assert cap.evaluate("el => el.checkValidity()")


def test_one_button_puts_every_task_and_seat_on_the_cheapest_model_and_one_brings_them_back(page):
    page.goto("/models")
    suggest = page.get_by_label("Model for Suggestions and Sharpen")
    expect(suggest).to_have_value("anthropic/claude-sonnet-5.5")
    page.get_by_role("button", name="Cheapest Models").click()
    asked = page.locator(".all-models .confirm")
    expect(asked).to_contain_text("Suggestions and Sharpen: Claude Sonnet 5.5 to Claude Haiku 5.5")
    expect(asked).to_contain_text("Council: The Skeptic: GPT-6 Luna to Claude Haiku 5.5")
    asked.get_by_role("button", name="Change 7 Models").click()
    expect(page.locator(".all-models").get_by_role("status")).to_have_text("7 Models changed.")
    expect(suggest).to_have_value("anthropic/claude-haiku-5.5")
    expect(page.locator("#seat-model-2")).to_have_value("anthropic/claude-haiku-5.5")
    expect(page.get_by_role("button", name="Cheapest Models")).to_be_disabled()

    page.get_by_role("button", name="Back to the default Models").click()
    page.locator(".all-models .confirm").get_by_role("button", name="Change 7 Models").click()
    expect(suggest).to_have_value("anthropic/claude-sonnet-5.5")
    expect(page.locator("#seat-model-2")).to_have_value("openai/gpt-6-luna")


# ── Fix A7: no work lost ──────────────────────────────────────────────────────────────


def test_a_note_typed_just_before_writing_the_core_text_is_kept(page, rudcon):
    page.goto("/ideas")
    number = _idea(page, rudcon, CHECKLIST)
    note = "Kept: typed just before moving on."
    page.locator(f"#idea-note-{number}").fill(note)
    _button(page, "Write the Core text").click()
    expect(page).to_have_url(f"{rudcon.base}/workshop/{number}")
    ideas = rudcon.api("GET", "/api/ideas").json()["ideas"]
    assert next(i for i in ideas if i["id"] == number)["note"] == note


def test_leaving_unsaved_text_asks_first(page, rudcon):
    leave = {"answer": False}
    page.on("dialog", lambda dialog: dialog.accept() if leave["answer"] else dialog.dismiss())

    def asks(action) -> None:
        with page.expect_event("dialog"):
            action()

    page.goto("/ideas")
    number = _idea(page, rudcon, VENDOR)
    page.locator(f"#idea-note-{number}").fill("Not saved yet.")
    sidebar = page.get_by_role("navigation")
    asks(lambda: sidebar.get_by_role("link", name="Archive", exact=True).click())
    expect(page).to_have_url(f"{rudcon.base}/ideas")

    # Opening another Idea with unsaved edits asks too.
    asks(lambda: page.locator(".idea-head", has_text=CHECKLIST).click())
    expect(page.locator(f"#idea-note-{number}")).to_have_value("Not saved yet.")

    leave["answer"] = True
    asks(lambda: sidebar.get_by_role("link", name="Archive", exact=True).click())
    expect(page).to_have_url(f"{rudcon.base}/archive")

    page.goto("/settings")
    page.locator("#voice-guide-text").fill("Short sentences, and an unsaved change.")
    leave["answer"] = False
    asks(lambda: sidebar.get_by_role("link", name="Models", exact=True).click())
    expect(page).to_have_url(f"{rudcon.base}/settings")


def test_a_failed_reload_keeps_the_screen_and_try_again_brings_it_up_to_date(page, rudcon):
    page.goto("/ideas")
    _idea(page, rudcon, VENDOR)
    page.evaluate("""() => {
        window.realFetch = window.fetch;
        window.fetch = (url, options) => String(url).startsWith("/api/ideas?")
            ? Promise.reject(new TypeError("the server is not answering"))
            : window.realFetch(url, options);
    }""")
    _button(page, "Close the Idea").click()
    expect(page.locator(".reload-failed")).to_be_visible()
    assert page.locator(".idea").count() > 0, "the list stays on the screen"
    page.evaluate("() => { window.fetch = window.realFetch; }")
    _button(page, "Try again", page.locator(".reload-failed")).click()
    expect(page.locator(".reload-failed")).to_have_count(0)


def test_the_start_page_can_be_tried_again(page):
    page.add_init_script("""
        window.down = true;
        const realFetch = window.fetch;
        window.fetch = (url, options) => window.down && String(url).startsWith("/api/start")
            ? Promise.reject(new TypeError("the server is not answering"))
            : realFetch(url, options);
    """)
    page.goto("/")
    again = _button(page, "Try again", page.locator(".notice-error"))
    expect(again).to_be_visible()
    page.evaluate("() => { window.down = false; }")
    again.click()
    expect(page.locator("#channels-heading")).to_be_visible()
    expect(page.locator(".notice-error")).to_have_count(0)


def test_removing_a_council_round_asks_first(page, rudcon):
    idea = rudcon.idea(LEAKS)
    page.goto(f"/workshop/{idea}")
    discard = page.locator(".council-discard")
    _button(page, "Remove this round", discard).click()
    expect(discard.locator(".confirm-inline")).to_contain_text("Remove this round?")
    _button(page, "Keep it", discard).click()
    assert len(rudcon.api("GET", f"/api/ideas/{idea}/council").json()["rounds"]) == 1


def test_withdrawing_a_piece_in_the_workshop_asks_first(page, rudcon):
    idea = rudcon.idea(CHEAPEST)
    page.goto(f"/workshop/{idea}")
    row = page.locator(".piece-row[data-channel=linkedin]")
    _button(page, "Withdraw", row).click()
    expect(row.locator(".confirm-inline")).to_contain_text("Withdraw it?")
    _button(page, "Withdraw it", row).click()
    expect(row).to_have_count(0)


# ── Fix A6: the Workshop's selection and the chat ────────────────────────────────────


def _last_chat_message(rudcon) -> str:
    """What the stand-in Model was last sent in the chat, its context included."""
    return rudcon.models.chats()[-1]["messages"][1]["content"]


def test_a_selected_passage_goes_with_a_message_only_when_ticked(page, rudcon):
    page.goto(f"/workshop/{rudcon.idea(LEAKS)}")
    _select(page, 0, 40)
    attach = page.locator(".chat-attach input")
    expect(attach).not_to_be_checked()
    _send(page, "Make it sharper.")
    expect(page.locator(".chat-answer[data-status=done]")).to_have_count(LEAKS_ANSWERS + 1)
    assert "the passage the author selected" not in _last_chat_message(rudcon)

    _select(page, 0, 40)
    page.locator(".chat-attach input").check()
    _send(page, "And this part?")
    expect(page.locator(".chat-answer[data-status=done]")).to_have_count(LEAKS_ANSWERS + 2)
    assert "the passage the author selected" in _last_chat_message(rudcon)


def test_insert_puts_the_passage_after_the_selection_and_keeps_it(page, rudcon):
    page.goto(f"/workshop/{rudcon.idea(LEAKS)}")
    core = page.locator("#core-text")
    before = core.input_value()
    _select(page, 0, 40)
    _send(page, "A better opening?")
    chat = page.get_by_role("complementary", name="Chat")
    _button(page, "Insert", chat.locator(".chat-insert", has_text=INSERT)).click()
    after = core.input_value()
    assert after.startswith(before[:40]), "the selected passage stays"
    assert INSERT in after and before[40:] in after
    assert after.index(INSERT) >= 40, "the passage goes after the selection"


def test_below_the_wide_layout_an_answer_does_not_move_the_page(page, rudcon):
    page.set_viewport_size({"width": 1100, "height": 900})
    page.goto(f"/workshop/{rudcon.idea(LEAKS)}")
    page.wait_for_load_state("networkidle")
    assert page.evaluate("window.scrollY") == 0
    gate = rudcon.models.hold("chat")
    _send(page, "Anything to cut?")
    page.evaluate("window.scrollTo(0, 0)")
    gate.set()
    expect(page.locator(".chat-answer[data-status=done]")).to_have_count(LEAKS_ANSWERS + 1)
    assert page.evaluate("window.scrollY") == 0


# ── Fixes A3 and A4: long jobs, seen from other screens ──────────────────────────────


def test_a_draft_asked_for_elsewhere_shows_on_the_channel_page_and_arrives(page, rudcon):
    idea = rudcon.idea(RED_TEAM)
    linkedin = {"targets": [{"channel": "linkedin", "format": "linkedin_post"}]}
    sent = rudcon.api("POST", f"/api/ideas/{idea}/pieces", linkedin)
    piece = next(p for p in sent.json()["pieces"] if p["channel"] == "linkedin")
    gate = rudcon.models.hold("draft")
    drafting = rudcon.meanwhile("POST", f"/api/pieces/{piece['id']}/draft", {})
    page.goto("/channels/linkedin")
    card = page.locator(f"#piece-{piece['id']}")
    expect(card).to_contain_text("A Model is drafting it…")
    expect(_button(page, "Draft it", card)).to_be_disabled()

    again = rudcon.api("POST", f"/api/pieces/{piece['id']}/draft", {})
    assert again.status_code == 409, "a second draft of it is refused"
    switching = rudcon.api("PUT", "/api/settings/demo", {"on": False})
    assert switching.status_code == 409, "Demo mode waits for the draft"

    gate.set()
    assert drafting.result(timeout=30).status_code == 200
    expect(_button(page, "Approve", card)).to_be_visible()  # the page looks again by itself


def test_a_piece_can_be_written_without_a_model(page, rudcon):
    page.goto("/channels/youtube")
    card = page.locator(".piece-card", has_text=CHEAPEST).filter(has_text="Not drafted yet")
    _button(page, "Write it myself", card).click()
    written = page.locator(".piece-card", has_text=CHEAPEST).filter(has_text="Written by you")
    expect(written.get_by_label("Title", exact=True)).to_have_value("")
    assert rudcon.models.chats() == [], "no Model was asked"


def test_the_version_a_redraft_replaced_can_be_brought_back(page, rudcon):
    page.goto("/channels/linkedin")
    card = page.locator(".piece-card", has_text=CHEAPEST)
    post = card.get_by_label("Post", exact=True)
    post.fill("My own version, edited by hand.")
    _button(page, "Redraft with a note", card).click()
    card.get_by_label("What should the redraft change?").fill("Shorter.")
    _button(page, "Redraft", card).click()
    expect(post).not_to_have_value("My own version, edited by hand.")
    _button(page, "Bring back your version from before the redraft", card).click()
    expect(post).to_have_value("My own version, edited by hand.")
    expect(_button(page, "Bring back the redraft", card)).to_be_visible()


def test_a_draft_takes_a_quick_redraft_a_rewritten_part_and_the_core_texts_changes(page, rudcon):
    page.goto("/channels/linkedin")
    card = page.locator(".piece-card", has_text=CHEAPEST)
    post = card.get_by_label("Post", exact=True)
    post.fill("My own version.")
    _button(page, "Clear takeaway", card).click()
    expect(post).to_have_value(DRAFTS["LinkedIn post"]["text"])
    redrafts = [b for b in rudcon.models.asked if "<note>" in b["messages"][1]["content"]]
    assert "End with one clear takeaway line." in redrafts[-1]["messages"][1]["content"]

    _button(page, "Rewrite this part", card).click()
    choices = card.get_by_role("group", name="New versions of the post")
    expect(choices.locator(".rewrite-option")).to_have_count(3)
    _button(page, "Use this", choices.locator(".rewrite-option").nth(1)).click()
    expect(post).to_have_value(OPTIONS[1])
    expect(choices).to_have_count(0)
    expect(card.locator(".save-state", has_text="Saved")).to_be_visible()

    idea = rudcon.idea(CHEAPEST)
    core = rudcon.api("GET", f"/api/ideas/{idea}/core-text").json()["core"]
    changed = {"text": core["text"] + " One more line.", "base_revision": core["revision"]}
    assert rudcon.api("PUT", f"/api/ideas/{idea}/core-text", changed).status_code == 200
    page.reload()
    card = page.locator(".piece-card", has_text=CHEAPEST)
    expect(card).to_contain_text("The Core text changed since this draft.")
    _button(page, "Bring the changes in", card).click()
    expect(card).not_to_contain_text("The Core text changed since this draft.")
    _button(page, "Bring back your version from before the redraft", card).click()
    expect(card.get_by_label("Post", exact=True)).to_have_value(OPTIONS[1])


def test_a_council_round_still_answering_is_followed_after_a_reload(page, rudcon):
    idea = rudcon.idea(LEAKS)
    gate = rudcon.models.hold("opinion")
    question = {"question": "Is the opening strong enough?", "seats": [1, 2]}
    asking = rudcon.meanwhile("POST", f"/api/ideas/{idea}/council", question)
    page.goto(f"/workshop/{idea}")
    last = page.locator(".council-round").last
    expect(last.locator(".council-working")).to_contain_text("answering")
    gate.set()
    assert asking.result(timeout=30).status_code == 200
    expect(_button(page, "Let them discuss", last)).to_be_visible()
    expect(last.locator(".council-working")).to_have_count(0)
