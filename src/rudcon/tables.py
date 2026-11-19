"""The database tables.

This module is called `tables`, not `models`: in Rudcon a Model is an AI model
(CONTEXT.md). Every change here needs a migration in rudcon/migrations/versions; a test
checks that the two agree.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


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
    # None when the provider reported no cost and no price is known.
    cost_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    ok: Mapped[bool] = mapped_column(Boolean, default=True)
    error: Mapped[str] = mapped_column(String(300), default="")
