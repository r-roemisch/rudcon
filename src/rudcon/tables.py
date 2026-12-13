"""The database tables.

This module is called `tables`, not `models`: in Rudcon a Model is an AI model
(CONTEXT.md). Every change here needs a migration in rudcon/migrations/versions; a test
checks that the two agree.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    false,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    """Now in UTC, without a time zone attached, because SQLite stores none."""
    return datetime.now(UTC).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class Setting(Base):
    """A value the Author set in Rudcon, kept as JSON under a name."""

    __tablename__ = "setting"

    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    value: Mapped[str] = mapped_column(Text)


class ModelCall(Base):
    """One call to a Model: the spending ledger behind the monthly cap."""

    __tablename__ = "model_call"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    # The task the call served, as the Models page names it: suggest, chat, adapt, ...
    task: Mapped[str] = mapped_column(String(40))
    purpose: Mapped[str] = mapped_column(String(80), default="")
    model: Mapped[str] = mapped_column(String(120))
    provider: Mapped[str] = mapped_column(String(40))
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    # How many of the output tokens the Model spent thinking, as the provider reported them.
    reasoning_tokens: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # None when the provider reported no cost and no price is known.
    cost_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    ok: Mapped[bool] = mapped_column(Boolean, default=True)
    error: Mapped[str] = mapped_column(String(300), default="")
    # The request that caused the call (rudcon.request_id), "" for work Rudcon started by
    # itself. The same id is on the request's log lines.
    request_id: Mapped[str] = mapped_column(String(64), default="", server_default="")
    # The version of the task's instructions the call was made with
    # (rudcon.prompt_versions), "" for a task without instructions.
    prompts: Mapped[str] = mapped_column(String(12), default="", server_default="")


class Subject(Base):
    """A field the Author makes content about. Each has its own Knowledge base."""

    __tablename__ = "subject"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    description: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    documents: Mapped[list[Document]] = relationship(back_populates="subject")


# Whose text a document is. Only the Author's own text may ever serve as an example of how
# the Author writes (docs/SPEC.md, section 6.7).
MINE = "mine"
SOMEONE_ELSE = "someone_else"


class Document(Base):
    """One item in a Subject's Knowledge base: a note, a file, or a web page."""

    __tablename__ = "document"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    subject_id: Mapped[int] = mapped_column(
        ForeignKey("subject.id", ondelete="RESTRICT"), index=True
    )
    # note, file or web_page
    kind: Mapped[str] = mapped_column(String(20))
    # text/plain, text/markdown, text/html or application/pdf: what it was read from.
    media_type: Mapped[str] = mapped_column(String(40))
    title: Mapped[str] = mapped_column(String(300))
    origin: Mapped[str] = mapped_column(String(20))
    url: Mapped[str] = mapped_column(String(2000), default="")
    filename: Mapped[str] = mapped_column(String(300), default="")
    # The original file, relative to the documents directory. Empty when none is kept.
    stored_path: Mapped[str] = mapped_column(String(500), default="")
    text: Mapped[str] = mapped_column(Text)
    content_hash: Mapped[str] = mapped_column(String(64), index=True)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Why it is not yet searchable by meaning, when it is not. Empty otherwise.
    meaning_error: Mapped[str] = mapped_column(String(300), default="")
    # The places that read like an instruction to a Model, as JSON: {"places": 2,
    # "examples": [...]} (rudcon.knowledge.instruction_check). Empty for a document added
    # before the check existed, until its page is first opened.
    instruction_like: Mapped[str] = mapped_column(Text, default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    subject: Mapped[Subject] = relationship(back_populates="documents")


# What happens to an Idea. "Open" is the start; the Author closes an Idea when nothing more
# will come of it, and discards one that should not have been captured.
OPEN = "open"
CLOSED = "closed"
DISCARDED = "discarded"
IDEA_STATUSES = (OPEN, CLOSED, DISCARDED)


class Idea(Base):
    """A captured thought that may become content (CONTEXT.md)."""

    __tablename__ = "idea"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(300))
    note: Mapped[str] = mapped_column(Text, default="")
    # The Subject it belongs to, when the Author has said. Removing the Subject keeps the Idea.
    subject_id: Mapped[int | None] = mapped_column(
        ForeignKey("subject.id", ondelete="SET NULL"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(20), default=OPEN, index=True)
    # Since when the Idea is on Deciding; None while it is on Ideas (docs/SPEC.md, 4.2).
    deciding_since: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # The answer to "Has it been done?", as JSON: the searches, a summary and the links.
    done_check: Mapped[str] = mapped_column(Text, default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    links: Mapped[list[IdeaLink]] = relationship(
        back_populates="idea",
        cascade="all, delete-orphan",
        order_by="IdeaLink.position",
    )


class IdeaLink(Base):
    """A web address that goes with an Idea: where it came from, or what it rests on."""

    __tablename__ = "idea_link"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    idea_id: Mapped[int] = mapped_column(ForeignKey("idea.id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(Integer, default=0)
    url: Mapped[str] = mapped_column(String(2000))
    title: Mapped[str] = mapped_column(String(300), default="")

    idea: Mapped[Idea] = relationship(back_populates="links")


IN_WORK = "in_work"
FINISHED = "finished"


class CoreText(Base):
    """The polished, Channel-neutral text of an Idea, written by the Author (CONTEXT.md).

    `revision` goes up with every saved change, so a Piece can tell whether the Core text
    has changed since it was made from it.
    """

    __tablename__ = "core_text"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    idea_id: Mapped[int] = mapped_column(
        ForeignKey("idea.id", ondelete="CASCADE"), unique=True, index=True
    )
    text: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default=IN_WORK)
    revision: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


DRAFT = "draft"
APPROVED = "approved"
PUBLISHED = "published"


class Piece(Base):
    """One publishable unit: a Core text adapted for one Channel in one Format."""

    __tablename__ = "piece"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    idea_id: Mapped[int] = mapped_column(ForeignKey("idea.id", ondelete="CASCADE"), index=True)
    channel: Mapped[str] = mapped_column(String(20), index=True)
    format: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(20), default=DRAFT, index=True)
    # The Piece as plain text, all parts in order, for copying and searching.
    text: Mapped[str] = mapped_column(Text, default="")
    # The Format's parts as JSON, such as {"title": ..., "summary": ...}. Empty until drafted.
    fields: Mapped[str] = mapped_column(Text, default="{}")
    # The Model's first draft, kept as it was: Feedback compares it with what was approved.
    first_draft: Mapped[str] = mapped_column(Text, default="")
    # The Author's notes asking for a redraft, oldest first, as a JSON list.
    redraft_notes: Mapped[str] = mapped_column(Text, default="[]")
    # Which of its versions (PieceVersion.number) it shows, with the Author's edits; 0 for
    # a Piece not drafted yet, or drafted before versions were kept.
    version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # Goes up with every saved change, so a save from another window cannot overwrite it.
    revision: Mapped[int] = mapped_column(Integer, default=0)
    # The Core text's revision it was last drafted from, and that Core text itself, so
    # that its changes since can be brought into the Piece.
    made_from_revision: Mapped[int] = mapped_column(Integer, default=0)
    made_from_text: Mapped[str] = mapped_column(Text, default="", server_default="")
    drafted_by: Mapped[str] = mapped_column(String(120), default="")
    drafted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # The day the Author plans to post it, if any.
    planned_for: Mapped[date | None] = mapped_column(Date, nullable=True)
    # Where it was published, recorded at Hand-off.
    url: Mapped[str] = mapped_column(String(2000), default="")
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # For a Blog post: the Markdown file it was last written to.
    exported_to: Mapped[str] = mapped_column(String(1000), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Passage(Base):
    """A stretch of text small enough to search and to quote.

    `source_kind` and `source_id` say what it belongs to: a document, or a Core text or
    Piece in the Archive. `subject_id` and `mine` are
    copied from the source, so a search can be narrowed without looking the source up. The
    word index (passage_fts) and the meaning index (passage_vec) are keyed by its id.
    """

    __tablename__ = "passage"
    __table_args__ = (Index("ix_passage_source", "source_kind", "source_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_kind: Mapped[str] = mapped_column(String(20))
    source_id: Mapped[int] = mapped_column(Integer)
    subject_id: Mapped[int] = mapped_column(Integer, index=True)
    mine: Mapped[bool] = mapped_column(Boolean)
    ordinal: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    # The section headings it sits under, such as "Method > Setup".
    heading: Mapped[str] = mapped_column(String(300), default="")
    page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    embedded: Mapped[bool] = mapped_column(Boolean, default=False)


# ── Statistics (docs/SPEC.md, section 7) ──────────────────────────────────────────────


class Connection(Base):
    """A Channel's link to its platform's numbers: whether it is on, whose account it
    reads, and how the last refresh went. The credentials themselves are never here: the
    keys sit in .env, and YouTube's sign-in is kept in a file only the Author can read."""

    __tablename__ = "connection"

    channel: Mapped[str] = mapped_column(String(20), primary_key=True)
    on: Mapped[bool] = mapped_column(Boolean, default=False)
    # The account read, as the platform names it: a YouTube channel's title, an X handle.
    account: Mapped[str] = mapped_column(String(200), default="")
    connected_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_refresh_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # The last refresh that worked: the platform still accepted Rudcon's access then.
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # Why the last refresh failed, in plain words, or "".
    last_error: Mapped[str] = mapped_column(String(500), default="")


class ChannelSnapshot(Base):
    """A Channel's numbers as read at one refresh."""

    __tablename__ = "channel_snapshot"
    __table_args__ = (Index("ix_channel_snapshot_taken", "channel", "taken_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    channel: Mapped[str] = mapped_column(String(20))
    taken_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    # Audience size: subscribers on YouTube, followers on X.
    audience: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Anything else read with it, as JSON: total views, the split into Shorts and
    # Livestreams, and so on.
    details: Mapped[str] = mapped_column(Text, default="{}")


class ChannelDay(Base):
    """One day of a Channel's Reach, and how its audience changed that day. Filled in from
    the platform where it gives past days (YouTube), from snapshots otherwise."""

    __tablename__ = "channel_day"

    channel: Mapped[str] = mapped_column(String(20), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    reach: Mapped[int] = mapped_column(Integer, default=0)
    audience_change: Mapped[int | None] = mapped_column(Integer, nullable=True)


class PieceNumbers(Base):
    """A published Piece's numbers as read at one refresh, matched through its URL."""

    __tablename__ = "piece_numbers"
    __table_args__ = (Index("ix_piece_numbers_piece", "piece_id", "taken_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    piece_id: Mapped[int] = mapped_column(ForeignKey("piece.id", ondelete="CASCADE"))
    taken_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    # As JSON: views, likes, comments on YouTube; impressions, likes, reposts on X.
    numbers: Mapped[str] = mapped_column(Text, default="{}")


# ── The Judge (docs/SPEC.md, section 6.3) ─────────────────────────────────────────────


class PieceVersion(Base):
    """One version of a Piece's draft: the first draft, a redraft, the Core text's changes
    brought in, or the Piece as the Author started it by hand. Every one is kept, with the
    Author's edits to it, and any can be brought back (docs/SPEC.md, section 4.9)."""

    __tablename__ = "piece_version"
    __table_args__ = (UniqueConstraint("piece_id", "number", name="uq_piece_version_number"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    piece_id: Mapped[int] = mapped_column(ForeignKey("piece.id", ondelete="CASCADE"), index=True)
    # 1 for the first, counting up in the order they were made.
    number: Mapped[int] = mapped_column(Integer)
    # The parts as JSON, as Piece.fields.
    fields: Mapped[str] = mapped_column(Text)
    # "model" (the first draft), "redraft", "update" (the Core text's changes brought in),
    # "author" (started by hand).
    made_by: Mapped[str] = mapped_column(String(20))
    # The Author's note for a redraft, if there was one.
    note: Mapped[str] = mapped_column(Text, default="")
    # The Model that wrote it and the version of the drafting instructions it was given
    # (rudcon.prompt_versions); both "" for a version the Author started by hand, or one
    # made before this was recorded.
    model: Mapped[str] = mapped_column(String(120), default="", server_default="")
    prompts: Mapped[str] = mapped_column(String(12), default="", server_default="")
    # The Core text it was made from, as Piece.made_from_revision and made_from_text: a
    # version brought back brings them back, so one made before the Core text's last changes
    # shows as older than the Core text again. None where it is not known: a version made
    # before migration 0023 and not shown then.
    made_from_revision: Mapped[int | None] = mapped_column(Integer, nullable=True)
    made_from_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Verdict(Base):
    """The Judge's result on one Idea, finished Core text or Piece, kept with what it
    judged, what it was shown, and which Model produced it."""

    __tablename__ = "verdict"
    __table_args__ = (Index("ix_verdict_target", "target", "target_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # "idea", "core_text" or "piece"
    target: Mapped[str] = mapped_column(String(20))
    target_id: Mapped[int] = mapped_column(Integer)
    model: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    # The text judged, as it was then.
    judged: Mapped[str] = mapped_column(Text, default="")
    # What the Judge was shown besides it, as JSON: past Core texts, best Pieces, sources.
    shown: Mapped[str] = mapped_column(Text, default="{}")
    # One entry per Criterion, as JSON: its level or percentage, sure or unsure, the
    # probabilities, and later a Second opinion and the Author's correction.
    results: Mapped[str] = mapped_column(Text, default="[]")


# ── The chat (docs/SPEC.md, section 6.4) ──────────────────────────────────────────────


class ChatMessage(Base):
    """One message of an Idea's conversation: the Author's, or a Model's answer."""

    __tablename__ = "chat_message"
    __table_args__ = (Index("ix_chat_message_idea", "idea_id", "id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    idea_id: Mapped[int] = mapped_column(ForeignKey("idea.id", ondelete="CASCADE"))
    role: Mapped[str] = mapped_column(String(20))  # "author" or "model"
    text: Mapped[str] = mapped_column(Text, default="")
    # The Model asked, as its catalogue id.
    model: Mapped[str] = mapped_column(String(120), default="")
    # The version of the chat's instructions an answer was written with
    # (rudcon.prompt_versions); "" for the Author's messages and for answers not finished.
    prompts: Mapped[str] = mapped_column(String(12), default="", server_default="")
    # done, working, waiting (for the Author to confirm web searches), interrupted, failed
    status: Mapped[str] = mapped_column(String(20), default="done")
    # The saved run of this answer (LangGraph thread), so it can be resumed after a restart.
    thread: Mapped[str] = mapped_column(String(60), default="")
    # As JSON: the Tools switched on and the selected passage, for an Author's message; the
    # steps taken, the sources used, passages to insert, and planned searches, for an answer.
    request: Mapped[str] = mapped_column(Text, default="{}")
    trail: Mapped[str] = mapped_column(Text, default="[]")
    sources: Mapped[str] = mapped_column(Text, default="[]")
    inserts: Mapped[str] = mapped_column(Text, default="[]")
    search_plan: Mapped[str] = mapped_column(Text, default="{}")
    error: Mapped[str] = mapped_column(String(500), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


# ── The Council (docs/SPEC.md, section 6.5) ───────────────────────────────────────────


class CouncilRound(Base):
    """One question put to the Council about an Idea's Core text: each member's opinion,
    and, if the Author asks for it, their discussion and the chair's summary."""

    __tablename__ = "council_round"
    __table_args__ = (Index("ix_council_round_idea", "idea_id", "id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    idea_id: Mapped[int] = mapped_column(ForeignKey("idea.id", ondelete="CASCADE"))
    question: Mapped[str] = mapped_column(Text)
    # The seats that took part, as they were: number, name, stance, Model, chair.
    seats: Mapped[str] = mapped_column(Text, default="[]")
    strong: Mapped[bool] = mapped_column(Boolean, default=False)
    # opinions, ready (waiting for the Author), discussing, done, interrupted
    status: Mapped[str] = mapped_column(String(20), default="opinions")
    thread: Mapped[str] = mapped_column(String(60), default="")
    # As JSON, one entry per seat: {seat, model, text, status, error}.
    opinions: Mapped[str] = mapped_column(Text, default="[]")
    replies: Mapped[str] = mapped_column(Text, default="[]")
    # The chair's summary: agreements, disagreements and proposals to insert.
    summary: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


# ── Suggestions and Sharpen (docs/SPEC.md, sections 4.2 and 6.2) ──────────────────────


class SuggestionRun(Base):
    """One press of Suggest: the Subjects and Tools chosen, and how the run went."""

    __tablename__ = "suggestion_run"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # As JSON: the Subjects asked for (empty: all), and the Tools switched on.
    subjects: Mapped[str] = mapped_column(Text, default="[]")
    tools: Mapped[str] = mapped_column(Text, default="[]")
    model: Mapped[str] = mapped_column(String(120), default="")
    # working, waiting (for the Author to confirm web searches), done, failed, interrupted
    status: Mapped[str] = mapped_column(String(20), default="working")
    thread: Mapped[str] = mapped_column(String(60), default="")
    trail: Mapped[str] = mapped_column(Text, default="[]")
    search_plan: Mapped[str] = mapped_column(Text, default="{}")
    error: Mapped[str] = mapped_column(String(500), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Suggestion(Base):
    """A proposed Idea. It becomes an Idea only when the Author accepts it (CONTEXT.md). A
    Sharpen variant belongs to the vague Idea it reformulates."""

    __tablename__ = "suggestion"
    __table_args__ = (Index("ix_suggestion_status", "status", "id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int | None] = mapped_column(
        ForeignKey("suggestion_run.id", ondelete="CASCADE"), nullable=True
    )
    # "suggest" from a run, or "sharpen" for a variant of an Idea.
    kind: Mapped[str] = mapped_column(String(20), default="suggest")
    title: Mapped[str] = mapped_column(String(300))
    note: Mapped[str] = mapped_column(Text, default="")
    # The one-line reason.
    reason: Mapped[str] = mapped_column(String(500), default="")
    # What it rests on, as JSON: web sources with links, Archive Pieces, documents.
    rests_on: Mapped[str] = mapped_column(Text, default="[]")
    subject_id: Mapped[int | None] = mapped_column(
        ForeignKey("subject.id", ondelete="SET NULL"), nullable=True
    )
    # new, accepted, dismissed, or set_aside: cleared with an older run's group on
    # Inspiration, unread, so it leaves no Feedback.
    status: Mapped[str] = mapped_column(String(20), default="new")
    # The Idea it became, or for Sharpen the Idea it reformulates.
    idea_id: Mapped[int | None] = mapped_column(
        ForeignKey("idea.id", ondelete="SET NULL"), nullable=True
    )
    model: Mapped[str] = mapped_column(String(120), default="")
    # The version of the Suggestion run's instructions it was written with
    # (rudcon.prompt_versions).
    prompts: Mapped[str] = mapped_column(String(12), default="", server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


# ── Feedback (docs/SPEC.md, section 6.8) ──────────────────────────────────────────────


class Feedback(Base):
    """What one action of the Author tells Rudcon about a Model's output, kept with what it
    refers to: a thumb, an edit to a draft, a redraft note, a decision on a Suggestion, or a
    correction to a Verdict. Statistics of published Pieces are their own Feedback, kept in
    piece_numbers."""

    __tablename__ = "feedback"
    __table_args__ = (Index("ix_feedback_target", "target", "target_id", "sub"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # thumb, edit, redraft_note, suggestion, correction
    kind: Mapped[str] = mapped_column(String(20))
    # What it refers to: suggestion, chat_message, council_round, piece, verdict
    target: Mapped[str] = mapped_column(String(20))
    target_id: Mapped[int] = mapped_column(Integer)
    # Within the target: a Council seat ("2", or "2r" for its reply), a Criterion.
    sub: Mapped[str] = mapped_column(String(40), default="")
    # The Model whose output it is about.
    model: Mapped[str] = mapped_column(String(120), default="")
    # Where a Lesson from it would belong: a Channel's adapting, suggest, chat, council,
    # judge.
    place: Mapped[str] = mapped_column(String(20), default="")
    # As JSON: the thumb and its reason, the draft before and after, the note, and so on.
    value: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    # When a Feedback review (rudcon.lessons) last looked at it.
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # What it was about was removed. It stays as learning material, but a new record that
    # gets the same number (SQLite reuses the highest one) must not inherit it.
    target_gone: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())


class Lesson(Base):
    """A short rule a Model proposed from collected Feedback. It applies only once the
    Author switches it on, in its one place (CONTEXT.md)."""

    __tablename__ = "lesson"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # A Channel's adapting (website, x, youtube, linkedin), "suggest", or "chat".
    place: Mapped[str] = mapped_column(String(20))
    text: Mapped[str] = mapped_column(String(500))
    # proposed, on, off
    status: Mapped[str] = mapped_column(String(20), default="proposed")
    # The Feedback items it rests on, as JSON ids, at least three.
    rests_on: Mapped[str] = mapped_column(Text, default="[]")
    model: Mapped[str] = mapped_column(String(120), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
