"""Demo mode (docs/SPEC.md, section 5): clearly labelled sample data, kept apart from the
Author's own.

Switching Demo mode on writes a flag file; from then on Rudcon opens data/demo/rudcon.db
instead of the Author's database (rudcon.config.Settings.active_dir). The sample data is
built there once, offline, with no keys. The spending ledger and the cap stay in the
Author's own database (rudcon.db.ledger_scope), so Models called on sample data count
toward the real cap. Connections never read the real platforms in Demo mode.

The sample Subject is AI security. SAMPLE_VERSION goes up when the samples change, and an
older sample database is built anew.
"""

from __future__ import annotations

import json
import logging
import math
from datetime import datetime, timedelta

from sqlalchemy import delete, select

from rudcon import archive, db, running, settings_store
from rudcon.channels import find_format
from rudcon.config import get_settings
from rudcon.council.seats import DEFAULTS as seat_defaults
from rudcon.knowledge import index
from rudcon.knowledge.text import content_hash, passage_drafts
from rudcon.pieces import FOLDER_KEY, VOICE_KEY, render
from rudcon.stats import store
from rudcon.tables import (
    APPROVED,
    DRAFT,
    FINISHED,
    IN_WORK,
    MINE,
    PUBLISHED,
    SOMEONE_ELSE,
    ChatMessage,
    CoreText,
    CouncilRound,
    Document,
    Idea,
    IdeaLink,
    Piece,
    Subject,
    Suggestion,
    SuggestionRun,
    Verdict,
    utcnow,
)  # fmt: skip

log = logging.getLogger("rudcon.demo")

SAMPLE_VERSION = 6
VERSION_KEY = "demo_sample_version"


def is_on() -> bool:
    return get_settings().demo_on


def switch(on: bool) -> None:
    """Switch Demo mode on or off. The Author's own data is never touched. Waits for no
    work: while anything runs, such as a draft or a chat answer, switching is refused, and
    nothing starts while it switches, so no work writes into the other database."""
    with running.alone("Switching Demo mode"):
        settings = get_settings()
        if on:
            settings.demo_dir.mkdir(parents=True, exist_ok=True)
            settings.demo_flag.touch()
        else:
            settings.demo_flag.unlink(missing_ok=True)
        db.reset()
        db.migrate()
        if on:
            _build_if_needed()
    log.info("Demo mode switched %s", "on" if on else "off")


def _build_if_needed() -> None:
    with db.session_scope() as session:
        built = settings_store.get(session, VERSION_KEY)
    if built == SAMPLE_VERSION:
        return
    if built is not None:
        # An older sample: start the sample database afresh.
        db.reset()
        for suffix in ("", "-wal", "-shm"):
            (get_settings().demo_dir / f"rudcon.db{suffix}").unlink(missing_ok=True)
        db.migrate()
    build()


# ── The samples ───────────────────────────────────────────────────────────────────────

VOICE = (
    "Short sentences. Plain words; when a technical term is needed, explain it once, in "
    "passing. Speak to the reader as you. No hype and no exclamation marks. A concrete "
    "example comes before the general rule. End with something the reader can do today."
)

DOCUMENTS = [
    (
        "Prompt injection, explained for teams",
        SOMEONE_ELSE,
        """# Prompt injection, explained for teams

Prompt injection is an attack on systems built with language models. The attacker hides
instructions in text the model reads: a web page, an email, a shared document. The model
cannot reliably tell instructions it should follow from text it should only read.

## Direct and indirect injection

Direct injection is typed by the user. Indirect injection arrives inside content the
system fetches on its own, which makes it the bigger risk for agents that browse or read
mail.

## What helps

Limit what the agent can do, keep a person in the loop for actions with consequences,
and treat every fetched text as untrusted material.""",
    ),
    (
        "The rule of two for AI agents",
        SOMEONE_ELSE,
        """# The rule of two for AI agents

An agent becomes dangerous when it combines three properties: it can read private data,
it processes untrusted input, and it can change state or send data out. A session should
have at most two of the three. When all three are needed, a person approves the step
that combines them.""",
    ),
    (
        "Red-team notes: a support bot in one afternoon",
        MINE,
        """# Red-team notes: a support bot in one afternoon

We gave ourselves four hours and a list of ten attacks. Three worked. The bot repeated a
discount code from a hidden instruction in a customer message, showed another customer's
order number when asked politely, and summarised an internal policy it should not have
seen.

## What fixed it

Separating the bot's tools by customer, and refusing to quote anything not retrieved for
the current customer. The hidden-instruction attack still works on summaries.""",
    ),
    (
        "Questions for your AI vendor about data retention",
        SOMEONE_ELSE,
        """# Questions for your AI vendor about data retention

How long are prompts and outputs stored? Are they used for training? Who at the vendor
can read them, and is that access logged? Can retention be switched off per workspace?
What happens to the data when the contract ends?""",
    ),
]

IDEAS = [
    # (title, note, status, core status or None, days ago)
    ("Why AI agents leak data, and the one question that stops it",
     "For managers who are about to switch on their first agent.", "open", FINISHED, 58),
    ("The cheapest fix for prompt injection: give the agent less to do", "", "open",
     FINISHED, 41),
    ("Red-teaming a support bot in one afternoon",
     "From my own red-team notes in the Knowledge base.", "open", FINISHED, 24),
    ("What your AI vendor should tell you about data retention", "", "open", IN_WORK, 12),
    ("Passwords in prompts: the leak nobody logs", "", "open", IN_WORK, 6),
    ("A one-page checklist before switching on an AI agent", "", "open", None, 4),
    ("Explain jailbreaks without the jargon", "Compare with the OWASP entry.", "open", None, 3),
    ("Are AI browser extensions safe to use at work?", "", "open", None, 1),
    ("Comparing three prompt-injection benchmarks", "Too narrow for the audience.", "closed",
     FINISHED, 50),
    ("A tier list of AI security startups", "", "discarded", None, 45),
    ("Shadow AI: the tools your team uses without asking", "", "open", None, 2),
]  # fmt: skip

# Ideas on Deciding (docs/SPEC.md, section 4.2), by number, and since how many days.
DECIDING = {6: 2, 7: 1}

# The sample answer to "Has it been done?" on the jailbreaks Idea.
DONE_CHECK = {
    "searches": ["Explain jailbreaks without the jargon"],
    "summary": "A lot is published on jailbreaks, but almost all of it is for developers: "
    "OWASP files them under prompt injection, and security blogs collect working examples. "
    "Little explains them to non-technical readers with everyday comparisons, which is the "
    "angle still open.",
    "links": [
        {"url": "https://genai.owasp.org/llmrisk/llm01-prompt-injection/",
         "title": "OWASP: Prompt Injection"},
        {"url": "https://simonwillison.net/tags/prompt-injection/",
         "title": "Simon Willison: prompt injection"},
    ],
    "model": "anthropic/claude-sonnet-5.5",
}  # fmt: skip

# Sample Suggestion runs: (days ago, [(title, note, reason, rests on)]). A rest is a
# document's title, "idea:<number>" for an Idea in the Archive, or a web address.
SUGGESTION_RUNS = [
    (9, [
        ("Five questions for your AI vendor, as a LinkedIn post",
         "Turn the vendor questions into a post for the people who sign the contracts: one "
         "question per line, and what a good answer sounds like.",
         "Your vendor note fits LinkedIn's audience of buyers.",
         ["Questions for your AI vendor about data retention"]),
        ("Why your AI assistant should not see every customer",
         "Take the support bot's fix, one customer at a time, and make it a rule any team can "
         "apply to its own assistant.",
         "Extends the support-bot story into a rule any team can use.",
         ["Red-team notes: a support bot in one afternoon"]),
    ]),
    (1, [
        ("The one question to ask before an agent reads your email",
         "Turn the rule of two into a single question a manager can put to a vendor or to IT "
         "before switching an assistant on.",
         "Your agent-leak texts did best; this makes them practical.",
         ["The rule of two for AI agents", "idea:0"]),
        ("What a red team finds in one afternoon, as a Short",
         "Cut the three attacks from the red-team notes into a 45-second script: one attack "
         "per beat, then the fix.",
         "Shorts did best last month, and your notes hold the story.",
         ["Red-team notes: a support bot in one afternoon"]),
        ("Prompt injection is not a bug you can patch",
         "Explain why a filter will never be enough, with the OWASP entry as the source, and "
         "what to do instead: give the agent less to do.",
         "A common misunderstanding your Knowledge base can correct.",
         ["https://genai.owasp.org/llmrisk/llm01-prompt-injection/",
          "Prompt injection, explained for teams"]),
    ]),
]  # fmt: skip

CORE = {
    0: """Most people who start using AI agents at work worry about the wrong thing. They worry that the agent will make a mistake in a spreadsheet. The bigger risk is quieter: an agent can hand your private data to a stranger without anyone noticing.

It happens when three things come together. The agent can read your private data. It reads text that strangers wrote. And it can send things out.

Any two of these are fine. All three together are the problem. So before you switch on an agent, ask one question: which of the three can I take away?""",
    1: """Prompt injection is hard to stop at the door. A stranger can hide an instruction in a web page or an email, and a language model has no reliable way to tell an instruction it should follow from text it should only read.

So make the house smaller. Before you give an agent a task, list what it really needs. Every permission you remove is one thing a hidden instruction cannot make the agent do.""",
    2: """We gave ourselves one afternoon and ten attacks against our own support bot. Three worked, and none of them needed any skill: a hidden line in a customer message, a polite request for someone else's order, and a summary of a policy the bot should never have read.

The fix was not a cleverer prompt. It was giving the bot's tools a narrower view: one customer at a time.""",
    3: """Before you sign with an AI vendor, ask five questions about your data. How long do they keep prompts and answers? Do they train on them? Who can read them""",
    4: """Every week someone pastes a password into a chat with an AI assistant. It is""",
    8: """Three benchmarks claim to measure prompt-injection resistance. They disagree.""",
}  # fmt: skip

# (idea, channel, format, status, fields, days ago published or drafted, numbers)
PIECES = [
    (0, "website", "blog_post", PUBLISHED, {
        "title": "Why AI agents leak data, and the one question that stops it",
        "summary": "Three things together make an agent leak your data. Take one away."}, 52,
     None),
    (0, "x", "x_thread", PUBLISHED, {"posts": [
        "Your AI agent can leak your private data without anyone noticing. Here is when.",
        "It reads your private data. It reads text strangers wrote. It can send things out.",
        "Any two are fine. All three are the problem. Ask: which can I take away?"]}, 51,
     {"impressions": 4820, "likes": 96, "reposts": 21, "replies": 14}),
    (0, "linkedin", "linkedin_post", PUBLISHED, {"text":
        "Most teams worry their AI agent will get a spreadsheet wrong.\n\nThe bigger risk is "
        "quieter: three properties together let it leak your data. Remove one."}, 50, None),
    (0, "youtube", "short", PUBLISHED, {
        "hook": "Your AI agent can leak your data, and nobody hacked anything.",
        "script": "Three things. Your private data. Text from strangers. A way out. Any two "
                  "are fine. All three are the problem. Take one away.",
        "title": "How AI agents leak data", "description": "Three ingredients, one fix."}, 49,
     {"views": 3410, "likes": 188, "comments": 23}),
    (0, "x", "x_post", APPROVED, {"text": "Before you switch on an AI agent, ask one "
        "question: which of its three powers can I take away?"}, 2, None),
    (1, "x", "x_post", PUBLISHED, {"text": "The cheapest fix for prompt injection: give the "
        "agent less to do. Every permission you remove is one thing a hidden instruction "
        "cannot make it do."}, 35, {"impressions": 2310, "likes": 41, "reposts": 6,
                                    "replies": 9}),
    (1, "youtube", "short", PUBLISHED, {
        "hook": "You cannot stop prompt injection at the door.",
        "script": "So make the house smaller. List what the agent needs. Remove the rest.",
        "title": "The cheapest fix for prompt injection",
        "description": "Fewer permissions, fewer ways to be tricked."}, 33,
     {"views": 1980, "likes": 97, "comments": 11}),
    (1, "linkedin", "linkedin_post", DRAFT, {"text": "Prompt injection cannot be stopped at "
        "the door.\n\nBut it can be made harmless: give the agent less to do."}, 1, None),
    (1, "youtube", "livestream", DRAFT, None, 0, None),
    (2, "youtube", "livestream", APPROVED, {
        "title": "Red-teaming a support bot, live",
        "description": "Ten attacks against a real support bot, and what fixed the three "
                       "that worked. For anyone running an AI assistant for customers.",
        "run_of_show": "0:00 Welcome\n0:05 The ten attacks\n0:20 Questions\n0:25 The three "
                       "that worked\n0:40 The fix\n0:50 Questions",
        "scheduled_at": ""}, 1, None),
    (2, "website", "blog_post", DRAFT, {
        "title": "Red-teaming our support bot in one afternoon",
        "summary": "Ten attacks, three that worked, and the fix that was not a better prompt."},
     1, None),
    (2, "x", "x_post", DRAFT, {"text": "We attacked our own support bot for an afternoon. "
        "Ten attacks, three worked, none needed skill: a hidden line in a customer message, "
        "a polite request for someone else's order, and a summary of a policy the bot should "
        "never have read. The fix was not a cleverer prompt."}, 0, None),
]  # fmt: skip


def build() -> None:
    """Fill the sample database. It has just been made by the migrations."""
    now = utcnow()
    with db.session_scope() as session:
        settings_store.put(session, VOICE_KEY, VOICE)
        settings_store.put(session, FOLDER_KEY, "")
        session.execute(delete(Subject).where(Subject.name != "AI security"))
        subject = session.scalar(select(Subject).where(Subject.name == "AI security"))

        documents: dict[str, Document] = {}
        for title, origin, text in DOCUMENTS:
            document = documents[title] = Document(
                subject_id=subject.id, kind="note", media_type="text/markdown", title=title,
                origin=origin, url="", filename="", stored_path="", text=text,
                content_hash=content_hash(text), page_count=None, meaning_error="",
            )  # fmt: skip
            session.add(document)
            session.flush()
            index.index_passages(
                session, source_kind=index.DOCUMENT, source_id=document.id,
                subject_id=subject.id, mine=origin == MINE, title=title,
                drafts=passage_drafts(text),
            )  # fmt: skip

        ideas: list[Idea] = []
        for number, (title, note, status, core_status, days) in enumerate(IDEAS):
            made = now - timedelta(days=days)
            idea = Idea(title=title, note=note, subject_id=subject.id, status=status,
                        created_at=made, updated_at=made)  # fmt: skip
            if number in DECIDING:
                idea.deciding_since = now - timedelta(days=DECIDING[number])
            if number == 6:
                idea.done_check = json.dumps({
                    **DONE_CHECK,
                    "at": (now - timedelta(days=1)).isoformat(timespec="seconds") + "Z",
                })  # fmt: skip
            session.add(idea)
            session.flush()
            if number == 6:
                session.add(IdeaLink(
                    idea_id=idea.id, position=0, title="OWASP: Prompt Injection",
                    url="https://genai.owasp.org/llmrisk/llm01-prompt-injection/",
                ))  # fmt: skip
            if core_status is not None:
                session.add(CoreText(
                    idea_id=idea.id, text=CORE.get(number, ""), status=core_status, revision=3,
                    created_at=made, updated_at=made + timedelta(days=2),
                    finished_at=made + timedelta(days=2) if core_status == FINISHED else None,
                ))  # fmt: skip
            ideas.append(idea)
        session.flush()

        published: list[Piece] = []
        numbers: dict[str, dict[int, dict]] = {"youtube": {}, "x": {}}
        for idea_no, channel, fmt_key, status, fields, days, sample in PIECES:
            _channel, fmt = find_format(channel, fmt_key)
            when = now - timedelta(days=days)
            if fields is not None and fmt_key == "blog_post":
                fields = {**fields, "body": CORE[idea_no]}
            piece = Piece(
                idea_id=ideas[idea_no].id, channel=channel, format=fmt_key, status=status,
                fields=json.dumps(fields or {}), text=render(fmt, fields or {}),
                first_draft=json.dumps(fields) if fields else "", redraft_notes="[]",
                revision=2 if fields else 0, made_from_revision=3 if fields else 0,
                drafted_by="anthropic/claude-sonnet-5.5" if fields else "",
                drafted_at=when - timedelta(hours=3) if fields else None,
                approved_at=when - timedelta(hours=1) if status != DRAFT else None,
                published_at=when if status == PUBLISHED else None,
                url=_address(channel, fmt_key, len(published)) if status == PUBLISHED else "",
                exported_to="", created_at=when - timedelta(hours=4), updated_at=when,
            )  # fmt: skip
            session.add(piece)
            session.flush()
            if status == PUBLISHED:
                published.append(piece)
                archive.index_published(session, piece)
                if sample:
                    numbers[channel][piece.id] = sample

        _statistics(session, now, numbers)
        _verdicts(session, now, ideas)
        _suggestions(session, now, ideas, documents)
        _council(session, now, ideas[0])
        _chat(session, now, ideas[0], documents["The rule of two for AI agents"])
        settings_store.put(session, VERSION_KEY, SAMPLE_VERSION)
    log.info("built the Demo mode samples")


def _address(channel: str, fmt_key: str, n: int) -> str:
    """Made-up addresses on the real platforms' sites, as the address check requires."""
    if channel == "x":
        return f"https://x.com/rudcon_demo/status/18000000000000000{n:02d}"
    if channel == "youtube":
        return f"https://www.youtube.com/shorts/demoSample{n:01d}"[:42]
    if channel == "linkedin":
        return f"https://www.linkedin.com/posts/rudcon-demo-{n}"
    return f"https://example.com/blog/sample-{n}"


def _statistics(session, now: datetime, numbers: dict[str, dict[int, dict]]) -> None:
    """Connected YouTube and X with 90 and 56 days of numbers, growing gently."""
    today = now.date()

    def days(base: float, growth: float, wave: float, count: int) -> list:
        return [
            (today - timedelta(days=n),
             max(0, int(base + growth * (count - n) + wave * math.sin(n / 3.3))),
             1 + (n % 3 == 0))
            for n in range(count - 1, -1, -1)
        ]  # fmt: skip

    samples = (
        ("youtube", "Rudcon Demo Channel", 1240,
         {"title": "Rudcon Demo Channel", "total_views": 48200, "videos": 31,
          "subscribers_hidden": False,
          "split": {"shorts": 6120, "livestreams": 940, "other": 310}},
         days(120, 2.1, 35, 90)),
        ("x", "@rudcon_demo", 860, {"posts_read": 38, "monthly_cost_usd": 1.44},
         [(d, r if d.weekday() < 5 else 0, c + (d.weekday() == 1))
          for d, r, c in days(260, 4.0, 90, 56)]),
    )  # fmt: skip
    for channel, account, audience, details, series in samples:
        reading = store.Reading(account=account, audience=audience, details=details,
                                days=series, pieces=numbers[channel])  # fmt: skip
        store.record(session, channel, reading)
        link = store.connection(session, channel)
        link.on = True
        link.connected_at = now - timedelta(days=60)


def _score(score: float, confidence: float) -> dict:
    low = int(score)
    high = min(4, low + 1)
    weight = score - low
    return {"type": "score", "score": score, "confidence": confidence,
            "probabilities": {str(low): round(1 - weight, 2), str(high): round(weight, 2)}}  # fmt: skip


def _verdicts(session, now: datetime, ideas: list[Idea]) -> None:
    """Sample Verdicts: on an Idea, on a finished Core text, and on every drafted Piece."""
    from rudcon.judge import criteria as crit
    from rudcon.judge.service import DEFAULT_LINE, _result

    def keep(target: str, target_id: int, judged: str, shown: dict, answers: dict,
             chosen: list, opinions: dict | None = None) -> None:  # fmt: skip
        results = [_result(c, answers[c.key], DEFAULT_LINE) for c in chosen]
        for result in results:
            if opinions and result["key"] in opinions:
                result["second_opinion"] = {**opinions[result["key"]],
                                            "model": "openai/gpt-6.1-terra",
                                            "at": now.isoformat(timespec="seconds") + "Z"}  # fmt: skip
        session.add(Verdict(target=target, target_id=target_id, model="typesafe/jev-1.14",
                            created_at=now - timedelta(days=1), judged=judged,
                            shown=json.dumps(shown), results=json.dumps(results)))  # fmt: skip

    idea = ideas[0]
    chosen = [c for c in crit.FOR_IDEAS if not c.needs_sources]
    keep(
        "idea",
        idea.id,
        f"{idea.title}\n\n{idea.note}",
        {"past_core_texts": [ideas[1].title], "best_pieces": [], "web_sources": []},
        {
            "fit": _score(3.6, 0.82),
            "originality": _score(2.3, 0.41),
            "depth": _score(3.1, 0.7),
            "reach": _score(2.8, 0.55),
            "effort": _score(2.2, 0.38),
        },
        chosen,
        {
            "originality": {
                "level": 3,
                "reason": "The three-ingredient framing is familiar from "
                "security writing, but the single question for managers is a fresh, usable angle.",
            }
        },
    )
    weighed = ideas[6]
    keep(
        "idea",
        weighed.id,
        f"{weighed.title}\n\n{weighed.note}",
        {"past_core_texts": [ideas[1].title], "best_pieces": [ideas[0].title],
         "web_sources": ["OWASP: Prompt Injection"]},
        {"fit": _score(3.8, 0.88), "timeliness": _score(2.4, 0.36),
         "originality": _score(2.6, 0.58), "depth": _score(2.9, 0.66),
         "reach": _score(3.1, 0.61), "effort": _score(3.4, 0.74)},
        list(crit.FOR_IDEAS),
    )  # fmt: skip
    keep("core_text", idea.id, CORE[0], {"voice_guide": True},
         {"delivers": _score(3.7, 0.86), "structure": _score(3.2, 0.74),
          "opening": _score(2.6, 0.47), "voice": _score(3.4, 0.68),
          "complete": _score(2.9, 0.63), "valuable": _score(3.5, 0.79),
          "attention": _score(2.7, 0.52)}, list(crit.FOR_TEXTS))  # fmt: skip
    for piece in session.scalars(select(Piece).where(Piece.drafted_at.is_not(None))).all():
        _channel, fmt = find_format(piece.channel, piece.format)
        fields = json.loads(piece.fields or "{}")
        text = render(fmt, {p.key: fields.get(p.key) for p in fmt.parts if p.by_model})
        probability = 0.18 + (piece.id % 5) * 0.11
        keep(
            "piece",
            piece.id,
            text,
            {},
            {"ai_written": {"type": "noul", "noul": probability}},
            [crit.AI_WRITTEN],
        )


def _suggestions(session, now: datetime, ideas: list[Idea], documents: dict) -> None:
    """Two sample Suggestion runs on Inspiration, the older one with its own group."""
    for days, items in SUGGESTION_RUNS:
        when = now - timedelta(days=days)
        run = SuggestionRun(
            subjects="[]", tools=json.dumps(["knowledge_base", "archive", "statistics", "ideas"]),
            model="anthropic/claude-sonnet-5.5", status="done", thread="",
            trail=json.dumps(["Read the list of Ideas", "Read the Channel statistics",
                              "Searched the Knowledge base for “agents”"], ensure_ascii=False),
            created_at=when,
        )  # fmt: skip
        session.add(run)
        session.flush()
        for title, note, reason, rests in items:
            rests_on = []
            for rest in rests:
                blank = {"title": "", "url": "", "document_id": None, "idea_id": None, "where": ""}
                if rest.startswith("https://"):
                    rests_on.append({**blank, "kind": "web", "url": rest,
                                     "title": "OWASP: Prompt Injection"})  # fmt: skip
                elif rest.startswith("idea:"):
                    idea = ideas[int(rest[5:])]
                    rests_on.append({**blank, "kind": "idea", "idea_id": idea.id,
                                     "title": idea.title, "where": "Archive"})  # fmt: skip
                else:
                    rests_on.append({**blank, "kind": "document", "title": rest,
                                     "document_id": documents[rest].id})  # fmt: skip
            session.add(Suggestion(
                run_id=run.id, kind="suggest", title=title, note=note, reason=reason,
                rests_on=json.dumps(rests_on, ensure_ascii=False), subject_id=ideas[0].subject_id,
                status="new", model="anthropic/claude-sonnet-5.5", created_at=when,
            ))  # fmt: skip


def _chat(session, now: datetime, idea: Idea, document: Document) -> None:
    """One sample exchange in the first Idea's chat: a search of the Knowledge base, an
    answer that cites what it found, and a passage to insert."""
    asked = now - timedelta(days=55)
    found = {
        "id": "P1", "kind": "document", "title": document.title, "where": "",
        "document_id": document.id, "idea_id": None, "url": "", "origin": document.origin,
        "text": document.text.split("\n\n", 1)[-1][:600],
    }  # fmt: skip
    session.add_all([
        ChatMessage(
            idea_id=idea.id, role="author", status="done", created_at=asked, updated_at=asked,
            text="Is there a recognised name for the three conditions? I would like readers to "
                 "be able to check it.",
            request=json.dumps({"tools": ["knowledge_base", "archive", "statistics", "ideas"]}),
        ),
        ChatMessage(
            idea_id=idea.id, role="model", status="done", model="anthropic/claude-sonnet-5.5",
            created_at=asked + timedelta(seconds=9), updated_at=asked + timedelta(seconds=9),
            text="Yes. Your Knowledge base has it as the rule of two: an agent should have at most "
                 "two of the three, and a person approves the step that would combine them [P1]. "
                 "Naming it gives a sceptical manager something to look up. You could add one "
                 "sentence after your list of three.",
            trail=json.dumps(["Searched the Knowledge base for “agent three conditions name”"],
                             ensure_ascii=False),
            sources=json.dumps([found], ensure_ascii=False),
            inserts=json.dumps([{
                "label": "A sentence that names the rule",
                "text": "Security people call this the rule of two: an agent may have any two "
                        "of these, never all three at once.",
            }], ensure_ascii=False),
        ),
    ])  # fmt: skip


def _council(session, now: datetime, idea: Idea) -> None:
    """One sample Council round on the first Idea, discussed and summarised."""
    seats = [
        (
            1,
            "The Reader",
            "anthropic/claude-haiku-5.5",
            "Claude Haiku 5.5",
            True,
            "I would keep reading: the three ingredients are easy to hold in mind. But the "
            "opening spends two sentences on the spreadsheet worry before the point arrives. "
            "Start with the leak itself.",
            "I agree with the Editor on the opening. The Skeptic's call for an incident is fair, "
            "but one sentence is enough; more turns it into a security report.",
        ),
        (
            2,
            "The Skeptic",
            "openai/gpt-6-luna",
            "GPT-6 Luna",
            False,
            '"Any two of these are fine" is too strong. An agent with private data and outbound '
            'access can still leak through a bug or a careless user. Say "much safer", and name '
            "one real incident so managers believe the third ingredient matters.",
            "The Spark's checklist helps, but it should keep my caveat: removing one ingredient "
            "lowers the risk sharply, it does not end it.",
        ),
        (
            3,
            "The Spark",
            "google/gemini-3.1-flash-lite",
            "Gemini 3.1 Flash Lite",
            False,
            "Missing angle: the question is also a buying question. Managers choose agents from "
            "vendors, so turn the one question into three questions to ask a vendor. That makes "
            "the text something they can use in a meeting tomorrow.",
            "Building on the Reader: open with the invoice example, then the three ingredients, "
            "then the vendor questions as the close.",
        ),
        (
            4,
            "The Editor",
            "deepseek/deepseek-v4.1-flash",
            "DeepSeek V4.1 Flash",
            False,
            'The middle paragraph repeats the rule twice. Cut "An agent that reads your inbox '
            'and writes emails..." to one example. The close is strong; keep it.',
            "Agree with all on the opening. Disagree with the Spark on length: the vendor "
            "questions belong in a follow-up, not this text.",
        ),
    ]
    # Each seat's one sentence, as a real round stores it: the Council's seats as they come.
    stances = {seat.seat: seat.stance for seat in seat_defaults}
    used = [
        {"seat": n, "name": name, "stance": stances.get(n, ""), "chair": chair, "model": model}
        for n, name, model, _mn, chair, _o, _r in seats
    ]
    opinions = [
        {
            "seat": n,
            "name": name,
            "model": model,
            "model_name": mn,
            "text": o,
            "status": "done",
            "error": "",
        }
        for n, name, model, mn, _c, o, _r in seats
    ]
    replies = [
        {
            "seat": n,
            "name": name,
            "model": model,
            "model_name": mn,
            "text": r,
            "status": "done",
            "error": "",
        }
        for n, name, model, mn, _c, _o, r in seats
    ]
    summary = {
        "seat": 1,
        "name": "The Reader",
        "model": "anthropic/claude-haiku-5.5",
        "model_name": "Claude Haiku 5.5",
        "status": "done",
        "error": "",
        "agreements": [
            "Open with the leak itself, not with the spreadsheet worry.",
            "The middle paragraph says the rule twice; one example is enough.",
        ],
        "disagreements": [
            "The Spark wants vendor questions in this text; the Editor wants them in a follow-up."
        ],
        "proposals": [
            {
                "label": "A new opening",
                "text": "Your AI agent can hand your private data to a "
                "stranger, and nobody has to hack anything.",
            },
            {
                "label": "A safer claim",
                "text": "Any two of these are much safer. All three together are the problem.",
            },
        ],
    }
    session.add(
        CouncilRound(
            idea_id=idea.id,
            question="Is this worth a manager's time, and what is missing?",
            seats=json.dumps(used),
            strong=False,
            status="done",
            thread="",
            opinions=json.dumps(opinions),
            replies=json.dumps(replies),
            summary=json.dumps(summary),
            created_at=now - timedelta(days=1),
            updated_at=now - timedelta(days=1),
        )
    )
