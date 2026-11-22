"""The screens in a real browser, on Demo mode's sample data: every screen opens cleanly at
desktop and phone width, and what the review of the finished tool found broken stays fixed
(docs/PLAN.md, "After the build"). Run with `uv run pytest -m browser`."""

from __future__ import annotations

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
    page's left column, where the Piece is worked on."""
    page.goto(f"/channels/{channel}")
    row = page.locator(".piece-row")
    for text in texts:
        row = row.filter(has_text=text)
    row.click()
    main = page.locator(".piece-main")
    expect(main).to_be_visible()
    return main


def _send(page: Page, text: str) -> None:
    """Send a message in the chat beside the Core text."""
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


def test_an_idea_is_closed_on_its_core_texts_page(page, rudcon):
    number = rudcon.idea(RED_TEAM)
    page.goto(f"/workshop/{number}")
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


def test_the_start_page_continues_with_what_waits_longest_and_folds_the_rest(page, rudcon):
    page.goto("/")
    expect(page.locator(".waiting-line")).to_contain_text("3 Pieces to approve")
    expect(page.locator(".tile").first).not_to_be_visible()  # Your Channels is folded
    page.locator(".start-channels .fold-summary").click()
    expect(page.locator(".tile")).to_have_count(4)
    page.get_by_role("link", name="Continue", exact=True).click()
    expect(page).to_have_url(f"{rudcon.base}/workshop/{rudcon.idea('What your AI vendor')}")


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


def test_a_channel_page_folds_its_connection_numbers_and_rules_below_its_pieces(page):
    page.goto("/channels/x")
    expect(page.locator(".piece-row")).to_have_count(2)  # in work, and waiting for Hand-off
    expect(page.locator(".channel-connection .fold-line")).to_contain_text("Demo mode")
    expect(page.locator(".channel-statistics .fold-line")).to_contain_text("860 followers")
    expect(page.locator(".stat-row")).to_have_count(0)  # loaded once its fold is opened
    page.locator(".channel-statistics .fold-summary").click()
    expect(page.locator(".stat-row")).to_be_visible()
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
    card = page.locator(".piece-main")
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
    card = _open_piece(page, "youtube", CHEAPEST, "Not drafted yet")
    _button(page, "Write it myself", card).click()
    expect(card).to_contain_text("Written by you")
    expect(card.get_by_label("Title", exact=True)).to_have_value("")
    assert rudcon.models.chats() == [], "no Model was asked"


def test_the_version_a_redraft_replaced_can_be_brought_back(page, rudcon):
    card = _open_piece(page, "linkedin", CHEAPEST)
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
    card = _open_piece(page, "linkedin", CHEAPEST)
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
    card = page.locator(".piece-main")
    expect(card).to_contain_text("The Core text changed since this draft.")
    _button(page, "Bring the changes in", card).click()
    expect(card).not_to_contain_text("The Core text changed since this draft.")
    _button(page, "Bring back your version from before the redraft", card).click()
    expect(card.get_by_label("Post", exact=True)).to_have_value(OPTIONS[1])


# ── The Piece's own page and its Preview ────────────────────────────────────────────


def test_the_preview_follows_the_draft_as_it_is_typed_and_shows_the_name_from_settings(
    page, rudcon
):
    card = _open_piece(page, "linkedin", CHEAPEST)
    preview = page.locator(".piece-side .pv-linkedin")
    expect(preview.locator(".pv-avatar")).to_have_text("Y")
    lines = ["First line.", "Second line.", "Third line.", "The fourth line, after the cut."]
    card.get_by_label("Post", exact=True).fill("\n".join(lines))
    expect(preview).to_contain_text("Third line.")
    expect(preview).not_to_contain_text("The fourth line")  # LinkedIn cuts after three lines
    _button(page, "…see more", preview).click()
    expect(preview).to_contain_text("The fourth line, after the cut.")

    assert (
        rudcon.api("PUT", "/api/settings/preview-name", {"name": "Ada Lovelace"}).status_code == 200
    )
    page.reload()
    expect(page.locator(".piece-side .pv-avatar")).to_have_text("AL")
    expect(page.locator(".piece-side")).to_contain_text("Ada Lovelace")


def test_a_short_shows_its_first_seconds_its_spoken_length_and_cue_lines(page, rudcon):
    idea = rudcon.idea(RED_TEAM)
    short = {"targets": [{"channel": "youtube", "format": "short"}]}
    sent = rudcon.api("POST", f"/api/ideas/{idea}/pieces", short).json()["pieces"]
    piece = next(p for p in sent if p["format"] == "short")
    assert rudcon.api("POST", f"/api/pieces/{piece['id']}/draft", {}).status_code == 200
    page.goto(f"/channels/youtube/pieces/{piece['id']}")
    side = page.locator(".piece-side")
    expect(side.locator(".pv-frame-hook")).to_have_text(DRAFTS["Short"]["hook"])
    # 7 words of hook and 11 of script, at 150 words a minute: too short for the rules.
    expect(side.locator(".pv-spoken")).to_have_text(
        "About 7 seconds spoken; the rules ask for 45 to 60."
    )
    cues = side.locator(".pv-cues li")
    expect(cues).to_have_count(6)
    expect(cues.first).to_have_text("0:00 " + DRAFTS["Short"]["hook"])


def test_on_a_narrow_screen_a_switch_shows_the_piece_or_its_preview(page):
    page.set_viewport_size({"width": 390, "height": 900})
    _open_piece(page, "x", RED_TEAM)
    expect(page.locator(".piece-side")).to_be_hidden()
    page.get_by_role("radio", name="Preview").check()
    expect(page.locator(".piece-side .pv-x-post")).to_be_visible()
    expect(page.locator(".piece-main")).to_be_hidden()
    page.get_by_role("radio", name="Edit").check()
    expect(page.locator(".piece-main")).to_be_visible()


def test_approving_moves_hand_off_beside_the_preview_and_publishing_points_to_the_archive(page):
    card = _open_piece(page, "x", RED_TEAM)
    _button(page, "Approve", card).click()
    expect(card).to_contain_text("Approved")
    expect(page.locator(".piece-side .pv-x-post")).to_be_visible()
    card.get_by_label("Where it is published").fill("https://x.com/someone/status/42")
    _button(page, "Mark published", card).click()
    expect(card).to_contain_text("It is in the Archive")
    page.goto("/channels/x")
    expect(page.locator(".piece-row", has_text=RED_TEAM)).to_have_count(0)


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
