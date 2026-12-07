"""The Council's seats (docs/SPEC.md, section 6.5): up to six, each a Model and a
one-sentence stance; one is the chair. Four come filled, with one Model each from
Anthropic, OpenAI, Google and a Chinese maker, all small; two start empty.

The switch to strong Models takes, per seat, its maker's strongest Model that has not
failed the Model check on the Models page: several strong Models may be blocked in the
Author's OpenRouter workspace (checked in step 4).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

from sqlalchemy.orm import Session

from rudcon import settings_store
from rudcon.errors import RudconError
from rudcon.llm import check
from rudcon.llm.catalogue import ModelSpec, load

SEATS_KEY = "council:seats"
MAX_SEATS = 6
TIERS = {"small": 0, "mid": 1, "strong": 2}


@dataclass(slots=True)
class Seat:
    seat: int  # 1 to 6
    name: str  # the stance's name, such as The Skeptic
    stance: str  # its one sentence
    model: str  # a language Model's id, or "" for an empty seat
    chair: bool = False
    # The Model the seat had, when the catalogue no longer lists it: the seat is then empty
    # until the Author picks another, and keeps its name and stance for it.
    gone: str = ""


DEFAULTS = [
    Seat(
        1,
        "The Reader",
        "Is this worth my time? I read as the audience does, and say where I would stop reading.",
        "anthropic/claude-haiku-5.5",
        chair=True,
    ),
    Seat(
        2,
        "The Skeptic",
        "What is weak or wrong? I test every claim and look for what a critic would attack.",
        "openai/gpt-6-luna",
    ),
    Seat(
        3,
        "The Spark",
        "Which ideas and angles are missing? I bring examples, surprises and other ways in.",
        "google/gemini-3.1-flash-lite",
    ),
    Seat(
        4,
        "The Editor",
        "Where does it drag? I look for what to cut, tighten and reorder.",
        "deepseek/deepseek-v4.1-flash",
    ),
    Seat(5, "", "", ""),
    Seat(6, "", "", ""),
]


def read(db: Session) -> list[Seat]:
    stored = settings_store.get(db, SEATS_KEY)
    if not isinstance(stored, list) or len(stored) != MAX_SEATS:
        seats = [Seat(**asdict(s)) for s in DEFAULTS]
    else:
        seats = [Seat(**item) for item in stored]
    catalogue = load()
    for seat in seats:
        spec = catalogue.models.get(seat.model)
        if seat.model and (spec is None or spec.kind != "language"):
            seat.gone, seat.model, seat.chair = seat.model, "", False
    return seats


def save(db: Session, seats: list[dict]) -> list[Seat]:
    catalogue = load()
    if len(seats) != MAX_SEATS:
        raise RudconError("The Council has six seats.", code="invalid_input", status=422)
    cleaned = []
    for number, given in enumerate(seats, start=1):
        model = str(given.get("model") or "")
        spec = catalogue.models.get(model)
        if model and (spec is None or spec.kind != "language"):
            raise RudconError(
                f"Seat {number} needs a language Model.", code="invalid_input", status=422
            )
        name = " ".join(str(given.get("name") or "").split())[:40]
        stance = " ".join(str(given.get("stance") or "").split())[:300]
        if model and not (name and stance):
            raise RudconError(
                f"Seat {number} needs a name and its one-sentence stance.",
                code="invalid_input",
                status=422,
            )
        chair = bool(given.get("chair")) and bool(model)
        cleaned.append(Seat(number, name, stance, model, chair))
    filled = [s for s in cleaned if s.model]
    if not filled:
        raise RudconError("Fill at least one seat.", code="invalid_input", status=422)
    if sum(s.chair for s in cleaned) != 1:
        for s in cleaned:
            s.chair = False
        filled[0].chair = True
    settings_store.put(db, SEATS_KEY, [asdict(s) for s in cleaned])
    return cleaned


def strong_model(model_id: str) -> str:
    """The seat's maker's strongest Model that has not failed the Model check."""
    catalogue = load()
    base = catalogue.models.get(model_id)
    if base is None:
        return model_id
    results = check.last_results()
    candidates = [
        spec
        for spec in catalogue.of_kind("language")
        if spec.maker == base.maker and results.get(spec.id, {}).get("ok", True)
    ]
    if not candidates:
        return model_id
    return max(candidates, key=lambda s: (TIERS.get(s.tier, 0), s.price_in)).id


def model_for(seat: Seat, strong: bool) -> ModelSpec:
    return load().models[strong_model(seat.model) if strong else seat.model]


def data(seat: Seat, strong_too: bool = True) -> dict:
    catalogue = load()
    spec = catalogue.models.get(seat.model)
    item = {
        **asdict(seat),
        "model_name": spec.name if spec else "",
        "maker": spec.maker if spec else "",
    }
    if strong_too and seat.model:
        strong = catalogue.models[strong_model(seat.model)]
        item["strong_model"], item["strong_model_name"] = strong.id, strong.name
    return item


# ── What a round costs, roughly ───────────────────────────────────────────────────────

# Tokens, as a rough guide: the material every member reads besides the Core text, and
# what each one writes.
OVERHEAD = 900
OPINION_OUT = 450
REPLY_OUT = 350
SUMMARY_OUT = 700


def estimate(seats: list[Seat], strong: bool, core_words: int) -> dict:
    """The expected cost in USD of the opinions, and of the discussion that may follow."""
    core = int(core_words * 1.4) + OVERHEAD
    opinions = discussion = 0.0
    specs = [model_for(s, strong) for s in seats]
    for spec in specs:
        opinions += (core * spec.price_in + OPINION_OUT * spec.price_out) / 1e6
        heard = core + OPINION_OUT * len(specs)
        discussion += (heard * spec.price_in + REPLY_OUT * spec.price_out) / 1e6
    chair = next((model_for(s, strong) for s in seats if s.chair), specs[0] if specs else None)
    if chair is not None:
        read = core + (OPINION_OUT + REPLY_OUT) * len(specs)
        discussion += (read * chair.price_in + SUMMARY_OUT * chair.price_out) / 1e6
    return {"opinions_usd": round(opinions, 4), "discussion_usd": round(discussion, 4)}
