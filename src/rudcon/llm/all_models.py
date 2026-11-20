"""Changing every Model at once on the Models page: each task and Council seat to the
cheapest Model of its kind, or back to the Models Rudcon comes with.

The cheapest is the Model with the lowest price for a typical call, which reads about three
tokens for each one it writes; of two at the same price, the one listed first in
models.toml. Search by meaning is left alone by both: another embedding Model means making
every Knowledge base searchable by meaning again. An empty Council seat stays empty, and a
seat the Author filled beyond the four that come filled has no default Model to go back to.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Literal

from sqlalchemy.orm import Session

from rudcon.council import seats as council_seats
from rudcon.llm import tasks
from rudcon.llm.catalogue import ModelSpec, load

Target = Literal["cheapest", "defaults"]
# Tokens a typical call reads for each one it writes. The Author's calls so far read from
# about 1 (the chat) to 15 (the Judge); over that whole range the same Models are cheapest.
READ_PER_WRITTEN = 3
LEFT_ALONE = frozenset({"embedding"})


@dataclass(frozen=True, slots=True)
class Change:
    what: str  # the task's name, or the Council seat's
    before: str  # the Models' names
    after: str
    model: str  # the new Model's id
    task: str = ""  # the task's key, or
    seat: int = 0  # the seat's number


def typical_price(spec: ModelSpec) -> float:
    """USD per million tokens of a typical call."""
    return (READ_PER_WRITTEN * spec.price_in + spec.price_out) / (READ_PER_WRITTEN + 1)


def cheapest(kind: str) -> ModelSpec:
    """The cheapest Model of a kind; min keeps the first of equals, in catalogue order."""
    return min(load().of_kind(kind), key=typical_price)


def _seat_default(number: int) -> str:
    return next((seat.model for seat in council_seats.DEFAULTS if seat.seat == number), "")


def changes(db: Session, to: Target) -> list[Change]:
    """What moving every task and seat to `to` would change; empty when nothing would."""
    catalogue = load()
    found: list[Change] = []
    for task in tasks.TASKS:
        if task.key in LEFT_ALONE:
            continue
        current = tasks.setting(db, task.key).model
        target = cheapest(task.kind) if to == "cheapest" else catalogue.models[
            catalogue.defaults[task.key]
        ]  # fmt: skip
        if target.id != current.id:
            found.append(Change(task.name, current.name, target.name, target.id, task=task.key))
    seat_cheapest = cheapest("language")
    for seat in council_seats.read(db):
        if not seat.model:
            continue
        target = seat_cheapest if to == "cheapest" else catalogue.models.get(
            _seat_default(seat.seat)
        )  # fmt: skip
        if target is not None and target.id != seat.model:
            before = catalogue.models[seat.model].name
            found.append(
                Change(f"Council: {seat.name}", before, target.name, target.id, seat=seat.seat)
            )
    return found


def apply(db: Session, to: Target) -> list[Change]:
    """Move every task and seat to `to`, and say what changed."""
    found = changes(db, to)
    for change in found:
        if change.task:
            tasks.change(db, change.task, model=change.model)
    by_seat = {change.seat: change.model for change in found if change.seat}
    if by_seat:
        seats = council_seats.read(db)
        for seat in seats:
            seat.model = by_seat.get(seat.seat, seat.model)
        council_seats.save(db, [asdict(seat) for seat in seats])
    return found
