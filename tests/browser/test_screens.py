"""The screens in a real browser, on Demo mode's sample data: every screen opens cleanly at
desktop and phone width, and what the review of the finished tool found broken stays fixed
(docs/PLAN.md, "After the build"). Run with `uv run pytest -m browser`."""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import Page, expect

from tests.browser.conftest import DONE_SUMMARY, FOUND, INSERT
from tests.fakes import DRAFTS, OPTIONS

pytestmark = pytest.mark.browser

LEAKS = "Why AI agents leak data"  # finished Core text, a Council round, published Pieces
LEAKS_ANSWERS = 1  # its sample chat already holds one answer
CHEAPEST = "The cheapest fix for prompt injection"  # a LinkedIn Piece in draft
RED_TEAM = "Red-teaming a support bot"  # finished Core text, no LinkedIn Piece yet
CHECKLIST = "A one-page checklist"  # on Ideas: no Core text yet
SHADOW = "Shadow AI"  # on Ideas too
JAILBREAKS = "Explain jailbreaks"  # on Deciding, judged, with an answer to Has it been done?
EXTENSIONS = "Are AI browser extensions"  # on Deciding, not judged yet

SCREENS = [
    "/", "/inspiration", "/ideas", "/deciding", "/workshop", "/channels/website", "/channels/x",
    "/channels/youtube", "/channels/linkedin", "/archive", "/models", "/knowledge", "/settings",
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


def _open_piece(page: Page, channel: str, *texts: str):
    """Open a Piece's own page from its Channel's page, by words on its line; returns the
    page, the Piece and its panel."""
    page.goto(f"/channels/{channel}")
    row = page.locator(".piece-row")
    for text in texts:
        row = row.filter(has_text=text)
    row.click()
    card = page.locator(".piece-page")
    expect(card.locator(".pp-panel")).to_be_visible()
    return card


def _fields(page: Page) -> None:
    """Show the Piece as one field per part instead of the Preview."""
    page.get_by_role("radio", name="Fields").check()


def _more(page: Page) -> None:
    """Open More in the Piece's panel."""
    more = page.locator(".pp-more")
    if more.get_attribute("open") is None:
        more.locator("> summary").click()


def _beside(page: Page, name: str) -> None:
    """Open a helper beside the Core text: its tab, Chat, Council or Judge."""
    tabs = page.get_by_role("group", name="Beside the text")
    tab = tabs.get_by_role("button", name=name, exact=True)
    if tab.get_attribute("aria-pressed") != "true":
        tab.click()


def _send(page: Page, text: str) -> None:
    """Send a message in the chat beside the Core text."""
    _beside(page, "Chat")
    chat = page.get_by_role("complementary", name="Chat")
    chat.get_by_role("textbox", name="Message", exact=True).fill(text)
    _button(page, "Send", chat).click()


# ── Every screen ──────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("width", [1440, 390])
def test_every_screen_opens_cleanly(page, rudcon, width):
    page.set_viewport_size({"width": width, "height": 900})
    pieces = [
        f"/channels/{channel}/pieces/{piece['id']}"
        for channel in ("website", "x", "youtube", "linkedin")
        for kind in ("in_work", "waiting")
        for piece in rudcon.api("GET", f"/api/channels/{channel}").json()[kind]
    ]
    for path in [*SCREENS, f"/workshop/{rudcon.idea(LEAKS)}", *pieces]:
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


def test_an_emptied_cap_field_is_not_saved_as_a_cap_of_0(page, rudcon):
    """An empty number field reads as 0, and a cap of 0 would stop every Model call."""
    page.goto("/models")
    cap = rudcon.api("GET", "/api/models").json()["spending"]["cap_usd"]
    assert cap > 0
    page.locator("#cap").fill("")
    page.get_by_role("button", name="Save cap").click()
    spending = page.locator("section[aria-labelledby=spending-heading]")
    expect(spending.locator(".notice-error")).to_have_text(
        "Type the cap as an amount in USD, 0 or more."
    )
    assert rudcon.api("GET", "/api/models").json()["spending"]["cap_usd"] == cap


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


def test_a_note_typed_just_before_deciding_on_an_idea_is_kept(page, rudcon):
    page.goto("/ideas")
    number = _idea(page, rudcon, CHECKLIST)
    note = "Kept: typed just before moving on."
    page.locator(f"#idea-note-{number}").fill(note)
    _button(page, "Decide on this").click()
    expect(page).to_have_url(f"{rudcon.base}/deciding/{number}")
    expect(page.locator(f"#idea-note-{number}")).to_have_value(note)
    assert rudcon.api("GET", f"/api/ideas/{number}").json()["note"] == note


def test_leaving_unsaved_text_asks_first(page, rudcon):
    leave = {"answer": False}
    page.on("dialog", lambda dialog: dialog.accept() if leave["answer"] else dialog.dismiss())

    def asks(action) -> None:
        with page.expect_event("dialog"):
            action()

    page.goto("/ideas")
    number = _idea(page, rudcon, SHADOW)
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
    _idea(page, rudcon, SHADOW)
    page.evaluate("""() => {
        window.realFetch = window.fetch;
        window.fetch = (url, options) => String(url).startsWith("/api/ideas?")
            ? Promise.reject(new TypeError("the server is not answering"))
            : window.realFetch(url, options);
    }""")
    _button(page, "Discard").click()
    expect(page.locator(".reload-failed")).to_be_visible()
    assert page.locator(".idea").count() > 0, "the list stays on the screen"
    page.evaluate("() => { window.fetch = window.realFetch; }")
    _button(page, "Try again", page.locator(".reload-failed")).click()
    expect(page.locator(".reload-failed")).to_have_count(0)


# ── Inspiration, Ideas, Deciding ──────────────────────────────────────────────────────


def test_inspiration_shows_rows_by_run_and_accepting_one_adds_it_to_ideas(page, rudcon):
    page.goto("/inspiration")
    groups = page.locator(".suggestion-group")
    expect(groups).to_have_count(2)
    rows = page.locator(".suggestion-row")
    expect(rows).to_have_count(5)
    first = rows.first
    title = first.locator(".suggestion-row-title").inner_text()
    first.locator(".suggestion-row-head").click()
    expect(first.locator(".suggestion-row-more")).to_be_visible()  # the note, sources, thumbs
    _button(page, "Accept", first).click()
    expect(page.locator(".notice-done")).to_contain_text("Added to Ideas")
    expect(rows).to_have_count(4)
    on_ideas = rudcon.api("GET", "/api/ideas?status=open&stage=new").json()["ideas"]
    assert title in [i["title"] for i in on_ideas]

    # The older run's group is folded, and cleared unread, without counting as dismissed.
    page.locator(".inspiration-older .fold-summary").click()
    older = groups.nth(1)
    _button(page, "Clear these", older).click()
    _button(page, "Clear them", older).click()
    expect(groups).to_have_count(1)
    assert rudcon.api("GET", "/api/lessons").json()["since_review"]["suggestion"] == 1


def test_closed_and_discarded_ideas_are_folded_below_and_a_discarded_one_comes_back(page, rudcon):
    discarded = rudcon.api("GET", "/api/ideas?status=discarded").json()["ideas"][0]
    page.goto("/ideas")
    folded = page.locator(".ideas-discarded")
    expect(folded.locator(".fold-line")).to_contain_text("1 Idea")
    expect(page.locator(".idea-head", has_text=discarded["title"])).to_have_count(0)  # not loaded
    folded.locator(".fold-summary").click()
    folded.locator(".idea-head", has_text=discarded["title"]).click()
    _button(page, "Restore", folded).click()
    expect(page.locator(".ideas-open .idea-head", has_text=discarded["title"])).to_be_visible()
    expect(folded.locator(".fold-line")).to_contain_text("0 Ideas")
    page.locator(".ideas-closed .fold-summary").click()
    expect(page.locator(".ideas-closed .idea")).to_have_count(1)


def test_an_idea_goes_from_ideas_to_deciding_is_judged_and_goes_into_the_workshop(page, rudcon):
    page.goto("/ideas")
    number = _idea(page, rudcon, SHADOW)
    _button(page, "Decide on this").click()
    expect(page).to_have_url(f"{rudcon.base}/deciding/{number}")
    expect(page.locator(".deciding-pick")).to_have_count(3)
    worth = page.locator(".deciding-judge")
    worth.locator(".fold-summary").click()  # the Judge is folded under the decision
    expect(worth.locator(".fold-line")).to_have_text("Not judged yet")
    _button(page, "Judge", worth).click()
    rows = worth.locator(".verdict-row-compact")
    expect(rows.first).to_contain_text("Fit")
    expect(worth.get_by_role("button", name="Second opinion")).to_have_count(0)  # folded
    rows.first.locator("summary").click()
    expect(rows.first.get_by_role("button", name="Second opinion")).to_be_visible()
    expect(page.locator(".deciding-pick", has_text=SHADOW)).to_contain_text("judged")
    expect(worth.locator(".fold-line")).to_contain_text("Fit")

    _button(page, "Go: write the Core text").click()
    expect(page).to_have_url(f"{rudcon.base}/workshop/{number}")
    assert rudcon.api("GET", f"/api/ideas/{number}").json()["core_text"] == "in_work"


def test_later_sends_an_idea_back_and_drop_keeps_the_reason(page, rudcon):
    extensions, jailbreaks = rudcon.idea(EXTENSIONS), rudcon.idea(JAILBREAKS)
    page.goto(f"/deciding/{extensions}")
    _button(page, "Later").click()
    expect(page.locator(".notice-done")).to_contain_text("went back to Ideas")
    expect(page).to_have_url(f"{rudcon.base}/deciding/{jailbreaks}")
    assert rudcon.api("GET", f"/api/ideas/{extensions}").json()["deciding_since"] is None

    _button(page, "Drop").click()
    page.get_by_label("Why drop it?").fill("Done to death.")
    _button(page, "Drop it").click()
    expect(page.locator(".notice-done")).to_contain_text("was dropped")
    expect(page.locator(".empty")).to_contain_text("Nothing to decide on")
    assert rudcon.api("GET", f"/api/ideas/{jailbreaks}").json()["status"] == "discarded"
    assert rudcon.api("GET", "/api/lessons").json()["since_review"]["drop"] == 1


def test_has_it_been_done_asks_first_then_its_pages_can_join_the_idea(page, rudcon):
    number = rudcon.idea(EXTENSIONS)
    page.goto(f"/deciding/{number}")
    page.locator(".deciding-done .fold-summary").click()
    check = page.locator(".done-check")
    _button(page, "Has it been done?", check).click()
    expect(check).to_contain_text("It costs about $")
    planned = "Are AI browser extensions safe to use at work?"
    expect(check.get_by_label("Search 1")).to_have_value(planned)
    assert not [b for b in rudcon.models.asked if "plugins" in b]  # nothing searched yet
    _button(page, "Search", check).click()
    expect(check.locator(".done-check-summary")).to_have_text(DONE_SUMMARY)
    expect(page.locator(".deciding-done .fold-line")).to_contain_text("1 page found")
    _button(page, "Add to the Idea", check).click()
    expect(check).to_contain_text("On the Idea")
    links = rudcon.api("GET", f"/api/ideas/{number}").json()["links"]
    assert links == [{"url": FOUND["url"], "title": FOUND["title"]}]
    # With a web source on the Idea, the Judge can ask about Timeliness.
    timeliness = page.locator(".judge-criteria label", has_text="Timeliness")
    expect(timeliness).not_to_have_attribute("data-greyed", "")


def test_the_core_texts_page_is_a_writing_desk_with_helpers_beside_it(page, rudcon):
    page.goto(f"/workshop/{rudcon.idea(LEAKS)}")
    expect(page.locator(".desk-panel")).to_be_hidden()  # the helpers wait until clicked
    page.get_by_role("button", name="Your note: For managers").click()
    expect(page.locator(".desk-note-body")).to_contain_text("Subject: AI security")
    _beside(page, "Council")
    round_ = page.locator(".council-round").first
    expect(round_.locator(".council-summary")).to_be_visible()  # the chair's summary first
    member = round_.locator(".council-card").first
    expect(member.locator(".council-card-text")).to_be_hidden()  # each member one line
    member.locator("summary").click()
    expect(member.locator(".council-card-text")).to_be_visible()

    page.set_viewport_size({"width": 390, "height": 844})  # the text and a helper take turns
    expect(page.locator("#core-text")).to_be_hidden()
    _beside(page, "Text")
    expect(page.locator("#core-text")).to_be_visible()
    expect(page.locator(".desk-panel")).to_be_hidden()

    page.goto("/workshop")  # the Core text last written in is on top
    expect(page.locator(".continue-card")).to_contain_text("Passwords in prompts")
    page.get_by_role("link", name="Continue writing").click()
    expect(page.locator(".desk-title")).to_have_text("Passwords in prompts: the leak nobody logs")


def test_an_idea_is_closed_on_its_core_texts_page(page, rudcon):
    number = rudcon.idea(RED_TEAM)
    page.goto(f"/workshop/{number}")
    _button(page, "More").click()
    _button(page, "Close the Idea").click()
    _button(page, "Close it").click()
    expect(page).to_have_url(f"{rudcon.base}/workshop")
    assert rudcon.api("GET", f"/api/ideas/{number}").json()["status"] == "closed"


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
    expect(page.locator("#waiting-heading")).to_be_visible()
    expect(page.locator(".notice-error")).to_have_count(0)


def test_the_start_page_continues_with_what_waits_longest_and_shows_its_numbers(page, rudcon):
    page.goto("/")
    waiting = page.locator(".waiting-line")
    expect(waiting.get_by_role("link")).to_have_count(6)  # every stop of the pipeline
    expect(waiting).to_contain_text("3 Pieces to approve")
    waiting.get_by_role("link", name="2 Ideas to decide on").click()
    expect(page).to_have_url(re.compile(r"/deciding$"))
    page.goto("/")
    expect(page.locator(".tile")).to_have_count(4)  # Your Channels is open: its numbers show
    expect(page.locator(".tile").first).to_be_visible()
    expect(page.locator(".best li").first).to_be_visible()  # and so are the best Pieces
    page.locator(".start-channels .fold-summary").click()  # it folds away on a click
    expect(page.locator(".tile").first).not_to_be_visible()
    page.get_by_role("link", name="Continue", exact=True).click()
    expect(page).to_have_url(f"{rudcon.base}/workshop/{rudcon.idea('What your AI vendor')}")


def test_a_link_to_a_part_of_a_long_page_leads_to_that_part(page, rudcon):
    page.goto("/")
    page.locator(".demo-banner").get_by_role("link", name="Switch it off").click()
    expect(page).to_have_url(f"{rudcon.base}/settings#demo-mode")
    expect(page.locator("#demo-heading")).to_be_in_viewport()  # several screens down the page
    parts = page.get_by_role("navigation", name="On this page")
    expect(parts).to_be_in_viewport()  # the page's parts stay at hand while it scrolls
    parts.get_by_role("link", name="Criteria", exact=True).click()
    expect(page.locator("#criteria-heading")).to_be_in_viewport()
    expect(page.locator("#demo-heading")).not_to_be_in_viewport()
    expect(page).to_have_url(f"{rudcon.base}/settings#criteria")
    page.goto("/models#council-seats")
    expect(page.locator("#seats-heading")).to_be_in_viewport()


def test_a_council_member_shows_its_face_its_model_and_who_made_it(page, rudcon):
    page.goto(f"/workshop/{rudcon.idea(LEAKS)}")
    _beside(page, "Council")
    round_ = page.locator(".council-round").first
    expect(round_.locator(".council-chair .seat-face")).to_have_text("R")  # the chair's face
    expect(round_.locator(".council-points[data-kind=agree] li").first).to_be_visible()
    member = round_.locator(".council-card").first
    expect(member.locator(".seat-face")).to_have_text("R")
    expect(member.locator(".council-card-name")).to_have_text("The Reader")
    expect(member.locator(".council-card-model")).to_have_text("Claude Haiku 5.5, Anthropic")
    expect(member.locator(".council-card-stance")).to_be_hidden()
    member.locator("summary").click()
    expect(member.locator(".council-card-stance")).to_contain_text("Is this worth my time?")


def test_while_a_round_runs_each_member_has_its_line(page, rudcon):
    idea = rudcon.idea(LEAKS)
    gate = rudcon.models.hold("opinion")
    page.goto(f"/workshop/{idea}")
    _beside(page, "Council")
    council = page.locator(".council")
    council.get_by_role("textbox").last.fill("Is the opening strong enough?")
    _button(page, "Ask the Council", council).click()
    last = page.locator(".council-round").last
    waiting = last.locator(".council-card-waiting")
    expect(waiting).to_have_count(4)  # every seat, named, before any has answered
    expect(waiting.first).to_contain_text("The Reader")
    expect(waiting.first).to_contain_text("answering…")
    gate.set()
    expect(waiting).to_have_count(0)
    expect(last.locator("details.council-card")).to_have_count(4)


def test_a_livestreams_preview_shows_its_title_on_the_picture(page, rudcon):
    page.goto("/channels/youtube")
    page.locator(".piece-row", has_text=RED_TEAM).click()
    picture = page.locator(".pp-preview .pv-frame-wide")
    expect(picture.locator(".pv-frame-headline")).to_have_text("Red-teaming a support bot, live")
    expect(picture.locator(".pv-badge")).to_contain_text("Upcoming")
    expect(page.locator(".pv-frame-note")).to_contain_text("stand-in")


def test_removing_a_council_round_asks_first(page, rudcon):
    idea = rudcon.idea(LEAKS)
    page.goto(f"/workshop/{idea}")
    _beside(page, "Council")
    discard = page.locator(".council-discard")
    _button(page, "Remove this round", discard).click()
    expect(discard.locator(".confirm-inline")).to_contain_text("Remove this round?")
    _button(page, "Keep it", discard).click()
    assert len(rudcon.api("GET", f"/api/ideas/{idea}/council").json()["rounds"]) == 1


def test_withdrawing_a_piece_in_the_workshop_asks_first(page, rudcon):
    idea = rudcon.idea(CHEAPEST)
    page.goto(f"/workshop/{idea}")
    row = page.locator(".desk-piece[data-channel=linkedin]")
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
    _beside(page, "Chat")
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


def test_a_chat_answer_shows_its_steps_and_its_words_while_it_is_written(page, rudcon):
    gate = rudcon.models.write_slowly()
    page.goto(f"/workshop/{rudcon.idea(LEAKS)}")
    _send(page, "How can I open stronger?")
    writing = page.locator(".chat-answer[data-status=working]")
    # The Tool it used is on its line, and the answer's first words are there, before the
    # answer is whole.
    expect(writing.locator(".chat-trail li")).to_have_count(1)
    expect(writing.locator(".chat-writing")).to_have_text("Open with a")
    expect(page.locator(".chat-author").last).to_have_text("How can I open stronger?")
    expect(page.locator(".chat-author", has_text="How can I open stronger?")).to_have_count(1)
    gate.set()
    done = page.locator(".chat-answer[data-status=done]")
    expect(done).to_have_count(LEAKS_ANSWERS + 1)
    expect(done.last.locator(".chat-words")).to_have_text("Open with a picture.")
    expect(done.last.locator(".chat-trail li")).to_have_count(1)
    expect(page.locator(".chat-writing")).to_have_count(0)


def test_a_source_an_answer_cites_leads_to_its_place_in_the_list_below(page, rudcon):
    page.goto(f"/workshop/{rudcon.idea(LEAKS)}")
    _beside(page, "Chat")
    answer = page.locator(".chat-answer[data-status=done]").first
    mark = answer.locator("a.cite").first
    cited = mark.inner_text()
    mark.click()
    listed = answer.locator(".chat-sources li:focus")
    expect(listed).to_have_count(1)
    expect(listed.locator(".chat-source-id")).to_have_text(cited)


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
    _beside(page, "Chat")  # below the wide layout, the chat takes the text's place
    page.wait_for_load_state("networkidle")
    assert page.evaluate("window.scrollY") == 0
    gate = rudcon.models.hold("chat")
    _send(page, "Anything to cut?")
    page.evaluate("window.scrollTo(0, 0)")
    gate.set()
    expect(page.locator(".chat-answer[data-status=done]")).to_have_count(LEAKS_ANSWERS + 1)
    assert page.evaluate("window.scrollY") == 0


# ── Fixes A3 and A4: long jobs, seen from other screens ──────────────────────────────


def test_a_channel_page_folds_its_connection_numbers_and_rules_below_its_pieces(page):
    page.goto("/channels/x")
    expect(page.locator(".piece-row")).to_have_count(2)  # in work, and waiting for Hand-off
    expect(page.locator(".channel-connection .fold-line")).to_contain_text("Demo mode")
    expect(page.locator(".channel-statistics .fold-line")).to_contain_text("860 followers")
    expect(page.locator(".stat-row").first).to_be_visible()  # the numbers show without a click
    expect(page.locator(".piece-numbers")).to_have_count(0)  # loaded once its fold is opened
    page.locator(".channel-published .fold-summary").click()
    expect(page.locator(".piece-numbers tbody tr")).to_have_count(2)
    page.locator(".channel-rules .fold-summary").click()
    expect(_button(page, "Save the rules").first).to_be_visible()


def test_a_draft_asked_for_elsewhere_shows_on_the_channel_and_piece_pages_and_arrives(page, rudcon):
    idea = rudcon.idea(RED_TEAM)
    linkedin = {"targets": [{"channel": "linkedin", "format": "linkedin_post"}]}
    sent = rudcon.api("POST", f"/api/ideas/{idea}/pieces", linkedin)
    piece = next(p for p in sent.json()["pieces"] if p["channel"] == "linkedin")
    gate = rudcon.models.hold("draft")
    drafting = rudcon.meanwhile("POST", f"/api/pieces/{piece['id']}/draft", {})
    page.goto("/channels/linkedin")
    row = page.locator(".piece-row", has_text=RED_TEAM)
    expect(row).to_contain_text("Being drafted…")
    row.click()
    card = page.locator(".piece-page")
    expect(card).to_contain_text("A Model is drafting it…")
    expect(_button(page, "Draft it", card)).to_be_disabled()

    again = rudcon.api("POST", f"/api/pieces/{piece['id']}/draft", {})
    assert again.status_code == 409, "a second draft of it is refused"
    switching = rudcon.api("PUT", "/api/settings/demo", {"on": False})
    assert switching.status_code == 409, "Demo mode waits for the draft"

    gate.set()
    assert drafting.result(timeout=30).status_code == 200
    expect(_button(page, "Approve", card)).to_be_visible()  # the page looks again by itself


def test_sent_pieces_are_drafted_on_the_server_and_arrive_after_a_reload(page, rudcon):
    x_post = {"targets": [{"channel": "x", "format": "x_post"}]}
    rudcon.api("POST", f"/api/ideas/{rudcon.idea(RED_TEAM)}/pieces", x_post)  # ticked next time
    vendor = rudcon.idea("What your AI vendor")
    rudcon.api("POST", f"/api/ideas/{vendor}/core-text/finish")
    gate = rudcon.models.hold("draft")
    page.goto(f"/workshop/{vendor}")
    _button(page, "Send to 1 Format").click()
    row = page.locator(".desk-piece[data-channel=x]")
    expect(row).to_contain_text("A Model is drafting it…")
    page.reload()  # the draft goes on without the page
    expect(row).to_contain_text("A Model is drafting it…")
    gate.set()
    expect(row).to_contain_text("Draft ready", timeout=15_000)  # the list looks again by itself


def test_a_piece_can_be_written_without_a_model(page, rudcon):
    card = _open_piece(page, "youtube", CHEAPEST, "Not drafted yet")
    _button(page, "Write it myself", card).click()
    expect(card).to_contain_text("Written by you")
    expect(card.get_by_label("Title, as YouTube shows it")).to_have_value("")
    _fields(page)
    expect(card.get_by_label("Title", exact=True)).to_have_value("")
    assert rudcon.models.chats() == [], "no Model was asked"


def test_every_version_of_a_draft_is_kept_and_earlier_brings_one_back(page, rudcon):
    card = _open_piece(page, "linkedin", CHEAPEST)
    _fields(page)
    post = card.get_by_label("Post", exact=True)
    post.fill("My own version, edited by hand.")
    _more(page)
    _button(page, "Redraft with a note", card).click()
    card.get_by_label("What should the redraft change?").fill("Shorter.")
    _button(page, "Redraft", card).click()
    expect(post).not_to_have_value("My own version, edited by hand.", timeout=15_000)
    versions = page.get_by_role("group", name="Versions of the draft")
    expect(versions).to_contain_text("Version 2 of 2")
    expect(versions).to_contain_text("Redrafted: Shorter.")
    _button(page, "Earlier", versions).click()
    expect(post).to_have_value("My own version, edited by hand.")
    expect(versions).to_contain_text("Version 1 of 2")
    _button(page, "Later", versions).click()  # the newer one was kept
    expect(post).not_to_have_value("My own version, edited by hand.")
    expect(versions).to_contain_text("Version 2 of 2")


def test_a_draft_takes_a_quick_redraft_a_rewritten_part_and_the_core_texts_changes(page, rudcon):
    card = _open_piece(page, "linkedin", CHEAPEST)
    _fields(page)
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
    card = page.locator(".piece-page")
    expect(card).to_contain_text("The Core text changed since this draft.")
    _button(page, "Bring the changes in", card).click()
    expect(card).not_to_contain_text("The Core text changed since this draft.")
    versions = page.get_by_role("group", name="Versions of the draft")
    expect(versions).to_contain_text("With the Core text's changes")
    _button(page, "Earlier", versions).click()
    expect(card.get_by_label("The post, as LinkedIn will show it")).to_have_value(OPTIONS[1])


# ── The Piece's own page and its Preview ────────────────────────────────────────────


def test_the_preview_follows_the_draft_as_it_is_typed_and_shows_the_name_from_settings(
    page, rudcon
):
    card = _open_piece(page, "linkedin", CHEAPEST)
    preview = page.locator(".pp-preview")
    expect(preview.locator(".pv-avatar")).to_have_text("Y")
    lines = ["First line.", "Second line.", "Third line.", "The fourth line, after the cut."]
    card.get_by_label("The post, as LinkedIn will show it").fill("\n".join(lines))
    # LinkedIn cuts after three lines: the rest is shaded where it is typed.
    expect(preview.locator(".pv-folded")).to_have_text("\nThe fourth line, after the cut.")
    _button(page, "Read it folded", card).click()
    expect(preview).to_contain_text("Third line.")
    expect(preview).not_to_contain_text("The fourth line")
    _button(page, "…see more", preview).click()
    expect(preview).to_contain_text("The fourth line, after the cut.")

    assert (
        rudcon.api("PUT", "/api/settings/preview-name", {"name": "Ada Lovelace"}).status_code == 200
    )
    page.reload()
    expect(page.locator(".pp-preview .pv-avatar")).to_have_text("AL")
    expect(page.locator(".pp-preview")).to_contain_text("Ada Lovelace")


def test_a_short_shows_its_first_seconds_its_spoken_length_and_cue_lines(page, rudcon):
    idea = rudcon.idea(RED_TEAM)
    short = {"targets": [{"channel": "youtube", "format": "short"}]}
    sent = rudcon.api("POST", f"/api/ideas/{idea}/pieces", short).json()["pieces"]
    piece = next(p for p in sent if p["format"] == "short")
    assert rudcon.api("POST", f"/api/pieces/{piece['id']}/draft", {}).status_code == 200
    page.goto(f"/channels/youtube/pieces/{piece['id']}")
    side = page.locator(".pp-preview")
    hook = side.get_by_label("Hook, said in the first seconds")
    expect(hook).to_have_value(DRAFTS["Short"]["hook"])
    # 7 words of hook and 11 of script, at 150 words a minute: too short for the rules.
    expect(side.locator(".pv-spoken")).to_have_text(
        "About 7 seconds spoken; the rules ask for 45 to 60."
    )
    cues = side.locator(".pv-cues li")
    expect(cues).to_have_count(6)
    expect(cues.first).to_have_text("0:00 " + DRAFTS["Short"]["hook"])


def test_on_a_narrow_screen_the_preview_comes_first_and_the_panel_under_it(page):
    page.set_viewport_size({"width": 390, "height": 900})
    card = _open_piece(page, "x", RED_TEAM)
    preview = page.locator(".pp-preview .pv-x-post")
    expect(preview).to_be_visible()
    panel = page.locator(".pp-panel")
    assert panel.bounding_box()["y"] > preview.bounding_box()["y"], "the panel is under it"
    _fields(page)
    expect(card.get_by_label("Post", exact=True)).to_be_visible()
    expect(preview).to_have_count(0)
    page.get_by_role("radio", name="Preview").check()
    expect(preview).to_be_visible()


def test_approving_moves_hand_off_beside_the_preview_and_publishing_points_to_the_archive(page):
    card = _open_piece(page, "x", RED_TEAM)
    _button(page, "Approve", card).click()
    expect(card).to_contain_text("Approved")
    expect(page.locator(".pp-preview .pv-x-post")).to_be_visible()
    card.get_by_label("Where it is published").fill("https://x.com/someone/status/42")
    _button(page, "Mark published", card).click()
    expect(card).to_contain_text("It is in the Archive")
    page.goto("/channels/x")
    expect(page.locator(".piece-row", has_text=RED_TEAM)).to_have_count(0)


def test_the_preview_is_typed_into_marks_what_is_over_and_ctrl_enter_approves(page, rudcon):
    card = _open_piece(page, "x", RED_TEAM)
    post = card.get_by_label("The post, as X will show it")
    post.fill("Too long. " * 30)
    over = page.locator(".pp-preview .pv-over")
    expect(over).to_be_visible()  # the words past 280 are marked where they are
    expect(page.locator(".pp-preview .counter-over")).to_have_text("300 / 280 — over the limit")
    expect(page.locator(".pp-panel .piece-problems")).to_contain_text("The post is 300")
    expect(_button(page, "Approve", card)).to_be_disabled()
    page.keyboard.press("Control+Enter")  # nothing to approve while something must be fixed
    expect(page.locator(".pp-panel .piece-problems")).to_be_visible()

    post.fill("Short enough now.")
    expect(over).to_have_count(0)
    expect(page.locator(".pp-status .save-state")).to_have_text("Saved")
    piece = page.url.rsplit("/", 1)[1]
    page.keyboard.press("Control+Enter")
    expect(card.get_by_label("Where it is published")).to_be_visible()
    assert rudcon.api("GET", f"/api/pieces/{piece}").json()["fields"]["text"] == "Short enough now."

    page.keyboard.press("Alt+ArrowRight")  # the next Piece waiting
    expect(page).not_to_have_url(f"{rudcon.base}/channels/x/pieces/{piece}")


def test_while_one_part_is_rewritten_the_others_can_still_be_typed_in(page, rudcon):
    idea = rudcon.idea(RED_TEAM)
    short = {"targets": [{"channel": "youtube", "format": "short"}]}
    [piece] = [p for p in rudcon.api("POST", f"/api/ideas/{idea}/pieces", short).json()["pieces"]
               if p["format"] == "short"]  # fmt: skip
    assert rudcon.api("POST", f"/api/pieces/{piece['id']}/draft", {}).status_code == 200
    page.goto(f"/channels/youtube/pieces/{piece['id']}")
    preview = page.locator(".pp-preview")
    gate = rudcon.models.hold("draft")
    hook_foot = preview.locator(".pv-part-foot", has_text="Hook")
    _button(page, "Rewrite this part", hook_foot).click()
    expect(preview.get_by_role("status")).to_have_text("Writing three versions…")
    hook = preview.get_by_label("Hook, said in the first seconds")
    expect(hook).to_have_attribute("readonly", "")  # the part being rewritten waits
    title = preview.get_by_label("Title, as YouTube shows it")
    expect(title).not_to_have_attribute("readonly", "")
    title.fill("A title typed meanwhile")
    gate.set()
    _button(page, "Use this", preview.locator(".rewrite-option").first).click()
    expect(hook).to_have_value(OPTIONS[0])
    expect(title).to_have_value("A title typed meanwhile")


def test_words_selected_in_the_preview_are_rewritten_alone(page, rudcon):
    card = _open_piece(page, "x", RED_TEAM)
    post = card.get_by_label("The post, as X will show it")
    before = post.input_value()
    cut = before.index(" ", 20)
    post.evaluate(
        """(el, end) => {
            el.focus();
            el.setSelectionRange(0, end);
            el.dispatchEvent(new MouseEvent("mouseup", { bubbles: true }));
        }""",
        cut,
    )
    bar = page.get_by_role("group", name="Rewrite the selected words")
    _button(page, "Shorter", bar).click()
    choices = page.get_by_role("group", name="New versions of the selected words")
    expect(choices.locator(".rewrite-option")).to_have_count(3)
    assert post.input_value() == before, "nothing changes until a version is chosen"
    _button(page, "Use this", choices.locator(".rewrite-option").nth(2)).click()
    expect(post).to_have_value(OPTIONS[2] + before[cut:])  # only the selected words changed
    expect(page.locator(".pp-status .save-state")).to_have_text("Saved")


def test_a_threads_posts_are_added_and_removed_in_the_preview(page, rudcon):
    idea = rudcon.idea(RED_TEAM)
    thread = {"targets": [{"channel": "x", "format": "x_thread"}]}
    [piece] = [p for p in rudcon.api("POST", f"/api/ideas/{idea}/pieces", thread).json()["pieces"]
               if p["format"] == "x_thread"]  # fmt: skip
    assert rudcon.api("POST", f"/api/pieces/{piece['id']}/draft", {}).status_code == 200
    page.goto(f"/channels/x/pieces/{piece['id']}")
    posts = page.locator(".pp-preview .pv-x-post")
    expect(posts).to_have_count(len(DRAFTS["X thread"]["posts"]))
    _button(page, "Add a post after this one", posts.first).click()
    expect(posts).to_have_count(len(DRAFTS["X thread"]["posts"]) + 1)
    page.get_by_label("Post 2, as X will show it").fill("A new second post.")
    _button(page, "Remove post 3", page.locator(".pp-preview")).click()
    expect(posts).to_have_count(len(DRAFTS["X thread"]["posts"]))
    expect(page.get_by_label("Post 2, as X will show it")).to_have_value("A new second post.")


def test_more_shows_what_the_model_was_told_each_with_where_to_change_it(page, rudcon):
    card = _open_piece(page, "x", RED_TEAM)
    expect(card.get_by_label("Planned for")).to_be_hidden()  # folded in More
    _more(page)
    told = page.locator(".pp-told")
    told.locator("> summary").click()
    expect(told).to_contain_text("One idea per post.")  # the X post's Adaptation rules
    expect(told.get_by_role("link", name="Change them on the X page")).to_have_attribute(
        "href", "/channels/x"
    )
    expect(told.get_by_role("link", name="Change it in Settings")).to_be_visible()
    expect(card.get_by_label("Planned for")).to_be_visible()
    expect(_button(page, "Withdraw", card)).to_be_visible()


def test_a_council_round_still_answering_is_followed_after_a_reload(page, rudcon):
    idea = rudcon.idea(LEAKS)
    gate = rudcon.models.hold("opinion")
    question = {"question": "Is the opening strong enough?", "seats": [1, 2]}
    asking = rudcon.meanwhile("POST", f"/api/ideas/{idea}/council", question)
    page.goto(f"/workshop/{idea}")
    _beside(page, "Council")
    last = page.locator(".council-round").last
    expect(last.locator(".council-working")).to_contain_text("answering")
    gate.set()
    assert asking.result(timeout=30).status_code == 200
    expect(_button(page, "Let them discuss", last)).to_be_visible()
    expect(last.locator(".council-working")).to_have_count(0)
