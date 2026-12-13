"""What a Model answers, as one typed shape per task.

Rudcon asks a Model for one JSON object, in a shape the task's prompt describes. A Model's
answer is not to be trusted to have that shape, so each shape is a class here, and the class
is the one place that says what is taken, what is repaired and what is refused:

- A text is a string. A number where a text belongs is taken as that text. Anything else
  there counts as missing.
- A list is a list. One line of text where a list belongs is a list of that one entry: read
  as a list it would be its letters. Anything else there is an empty list. An entry that
  does not fit is left out and the others are kept.
- An answer is refused only when nothing usable is left. `read` and `of` then raise
  ValueError with a reason short enough to tell the Model, which is asked once more where
  the task allows it.

Two shapes are stricter, because their callers have nothing to fall back on inside the
answer: the order of a search's results and the options for a part of a draft must be the
lists they were asked as.

Nothing here is sent to a Model. The shapes are described to it in the prompts, in words;
the draft of a Piece is not here either, as its shape depends on the Format
(rudcon.adapting.parse_draft).
"""

from __future__ import annotations

import json
from typing import Annotated, Self

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)


def json_object(text: str) -> dict:
    """The JSON object in a Model's answer, which may come inside a code fence."""
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("there is no JSON object in it")
    try:
        value = json.loads(text[start : end + 1])
    except json.JSONDecodeError as exc:
        raise ValueError(f"its JSON does not parse ({exc.msg})") from exc
    if not isinstance(value, dict):
        raise ValueError("it is not a JSON object")
    return value


def why(problem: ValidationError) -> str:
    """What was wrong, in the shape's own words: the first thing, as a Model asked once
    more is told one thing to put right."""
    return str(problem.errors()[0]["msg"]).removeprefix("Value error, ")


# ── What counts as a text, and as a list ──────────────────────────────────────────────


def _text(value: object) -> str:
    """A string as it is and a number as its text; anything else, and 0, is no text."""
    if isinstance(value, str):
        return value
    if isinstance(value, int | float) and not isinstance(value, bool) and value:
        return str(value)
    return ""


def _written(value: object) -> str:
    """A string as it is; anything else is no text. For the texts a Model writes for the
    Author to read, where a number is not an answer."""
    return value if isinstance(value, str) else ""


def _line(value: object) -> str:
    """A text on one line, its runs of whitespace as single spaces."""
    return " ".join(_text(value).split())


def _entries(value: object) -> list:
    """A list as it is; one line of text as a list of that one entry; anything else as
    an empty list."""
    if isinstance(value, str):
        return [value] if value.strip() else []
    return value if isinstance(value, list) else []


def _fitting(shape: type[BaseModel], value: object) -> list:
    """The entries that have the shape; the others are left out."""
    kept = []
    for entry in _entries(value):
        try:
            kept.append(shape.model_validate(entry))
        except ValidationError:
            continue
    return kept


Text = Annotated[str, BeforeValidator(_text)]
Written = Annotated[str, BeforeValidator(_written)]
Line = Annotated[str, BeforeValidator(_line)]


class Answer(BaseModel):
    """A shape a Model was asked to answer in. What else the answer holds is ignored."""

    model_config = ConfigDict(extra="ignore")

    @classmethod
    def of(cls, answer: object) -> Self:
        """The answer in its shape. Raises ValueError saying what is wrong."""
        try:
            return cls.model_validate(answer)
        except ValidationError as problem:
            raise ValueError(why(problem)) from problem

    @classmethod
    def read(cls, text: str) -> Self:
        """The answer in a Model's text. Raises ValueError saying what is wrong."""
        return cls.of(json_object(text))


# ── The chat and the Suggestion run: a step, a Tool, an answer ────────────────────────


class ToolUse(Answer):
    """The Tool a Model asks for, and what it gives it. The name is taken as whatever was
    written there: a name no Tool has is answered with "not available", which tells the
    Model more than a refusal would. The input is checked by the Tool's own shape
    (rudcon.chat.tools)."""

    use: Annotated[str, BeforeValidator(str)] = "None"
    input: dict = {}

    @field_validator("input", mode="before")
    @classmethod
    def no_input_unless_an_object(cls, value: object) -> dict:
        return value if isinstance(value, dict) else {}


class ChatStep(Answer):
    """What the chat's Model writes at each step: its answer, or a Tool to use."""

    answer: Written = ""
    use: Written = ""

    @model_validator(mode="after")
    def one_of_the_two(self) -> Self:
        if not self.answer.strip() and not self.use.strip():
            raise ValueError('it has neither an "answer" nor a Tool to "use"')
        return self


class ProposedPassage(Answer):
    """A passage a Model proposes for the Core text: the chat's "insert", and a proposal
    of the Council's summary."""

    label: str = "A passage"
    text: str

    @field_validator("label", mode="before")
    @classmethod
    def a_label_of_its_own_or_the_plain_one(cls, value: object) -> str:
        return (_text(value) or "A passage")[:120]

    @field_validator("text", mode="before")
    @classmethod
    def words_to_insert(cls, value: object) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("a proposed passage has no text")
        return value


MOST_PROPOSED = 5


class ChatAnswer(Answer):
    """The chat's answer: its words, the passages it proposes for the Core text, and the
    sources it says it used, by the names they were given under (P1, W2)."""

    answer: Written = ""
    insert: list[ProposedPassage] = []
    used: list[str] = []

    @field_validator("insert", mode="before")
    @classmethod
    def the_first_passages_that_have_text(cls, value: object) -> list:
        return _fitting(ProposedPassage, value)[:MOST_PROPOSED]

    @field_validator("used", mode="before")
    @classmethod
    def names_of_sources(cls, value: object) -> list[str]:
        return [
            str(name)
            for name in _entries(value)
            if isinstance(name, str | int) and not isinstance(name, bool)
        ]


class Variant(Answer):
    """An Idea as a Model puts it: a variant from Sharpen, and the core of a Suggestion."""

    title: str = Field(default="", validate_default=True)
    note: str = ""
    reason: str = ""

    @field_validator("title", mode="before")
    @classmethod
    def a_title(cls, value: object) -> str:
        title = _text(value).strip()
        if not title:
            raise ValueError("it has no title")
        return title[:300]

    @field_validator("note", mode="before")
    @classmethod
    def a_note(cls, value: object) -> str:
        return _text(value)[:3000]

    @field_validator("reason", mode="before")
    @classmethod
    def a_reason(cls, value: object) -> str:
        return _text(value)[:500]


class Variants(Answer):
    """Sharpen's answer: variants of a vague Idea."""

    variants: list[Variant] = Field(default_factory=list, validate_default=True)

    @field_validator("variants", mode="before")
    @classmethod
    def those_with_a_title(cls, value: object) -> list:
        found = _fitting(Variant, value)
        if not found:
            raise ValueError("no variants")
        return found


class WrittenSuggestion(Variant):
    """A Suggestion as a Model writes it: what it rests on by the names the passages were
    given under (P1, W2, idea 14), and its Subject by name."""

    rests_on: list[str] = []
    subject: Text = ""

    @field_validator("rests_on", mode="before")
    @classmethod
    def names_of_what_it_rests_on(cls, value: object) -> list[str]:
        return [name.strip() for name in _entries(value) if isinstance(name, str)]


class Suggestions(Answer):
    """A Suggestion run's answer. A run that wrote none with a title is the caller's to
    refuse: it says what the Author can do about it."""

    suggestions: list[WrittenSuggestion] = []

    @field_validator("suggestions", mode="before")
    @classmethod
    def those_with_a_title(cls, value: object) -> list:
        return _fitting(WrittenSuggestion, value)


# ── Lessons ───────────────────────────────────────────────────────────────────────────


def _item_number(value: object) -> int | None:
    """The number of an item of Feedback: a whole number, or one written as text."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value >= 0 else None
    if isinstance(value, str) and value.isascii() and value.isdigit() and len(value) <= 10:
        return int(value)
    return None


class ProposedLesson(Answer):
    """A Lesson a Model proposes: where it belongs, its text, and the numbers of the
    items of Feedback it rests on. Whether the place exists, the items are among those
    shown and they are enough is the caller's to check."""

    place: Written = ""
    text: str = ""
    rests_on: list[int] = []

    @field_validator("text", mode="before")
    @classmethod
    def one_line(cls, value: object) -> str:
        return _line(value)[:500]

    @field_validator("rests_on", mode="before")
    @classmethod
    def numbers_of_items(cls, value: object) -> list[int]:
        numbers = (_item_number(entry) for entry in _entries(value))
        return [number for number in numbers if number is not None]


class Lessons(Answer):
    """What a review of the Feedback answers."""

    lessons: list[ProposedLesson] = []

    @field_validator("lessons", mode="before")
    @classmethod
    def those_that_are_lessons(cls, value: object) -> list:
        return _fitting(ProposedLesson, value)


# ── The Council's summary ─────────────────────────────────────────────────────────────

MOST_POINTS = 8


def _points(value: object) -> list[str]:
    """The points of one of the summary's lists. One written as a line of text, not as a
    list of one, is one point."""
    points = (_text(point) for point in _entries(value))
    return [point for point in points if point.strip()][:MOST_POINTS]


Points = Annotated[list[str], BeforeValidator(_points)]


class CouncilSummary(Answer):
    """The chair's summary of a round: where the seats agree, where they do not, and the
    passages proposed for the Core text."""

    agreements: Points = []
    disagreements: Points = []
    proposals: list[ProposedPassage] = []

    @field_validator("proposals", mode="before")
    @classmethod
    def the_first_passages_that_have_text(cls, value: object) -> list:
        return _fitting(ProposedPassage, value)[:MOST_PROPOSED]


# ── Has it been done ──────────────────────────────────────────────────────────────────


class DoneSummary(Answer):
    """What the web says about whether an Idea has been done, in a few sentences."""

    summary: str = Field(default="", validate_default=True)

    @field_validator("summary", mode="before")
    @classmethod
    def one_paragraph(cls, value: object) -> str:
        summary = _line(value)
        if not summary:
            raise ValueError("no summary")
        return summary[:1200]


# ── The Second opinion ────────────────────────────────────────────────────────────────


def _within(low: int, high: int, wrong: str):
    """A whole number from `low` to `high`, rounded from what was written, or none: the
    material was not enough to judge."""

    def read(value: object) -> int | None:
        if value is None:
            return None
        if not isinstance(value, int | float) or not low <= value <= high:
            raise ValueError(wrong)
        return round(value)

    return read


class Opinion(Answer):
    """The Second opinion's written reason, which every one must have."""

    reason: str = Field(default="", validate_default=True)

    @field_validator("reason", mode="before")
    @classmethod
    def a_reason(cls, value: object) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError('"reason" is missing')
        return value.strip()


class PercentOpinion(Opinion):
    """For a Criterion measured in percent."""

    percent: Annotated[
        int | None, BeforeValidator(_within(0, 100, '"percent" is not a number from 0 to 100'))
    ] = None


class LevelOpinion(Opinion):
    """For a Criterion with levels."""

    level: Annotated[
        int | None, BeforeValidator(_within(1, 5, '"level" is not a level from 1 to 5'))
    ] = None


# ── Search's two optional steps ───────────────────────────────────────────────────────


class Reworded(Answer):
    """A question written as two more searches. One left out is searched without."""

    plain: Line = ""
    other_language: Line = ""


class Reordered(Answer):
    """The names of a search's passages (S1, S2) in the order a Model put them. Which of
    them name a passage is the caller's to say: it knows how many there were."""

    order: list[str] = Field(default=None, validate_default=True)

    @field_validator("order", mode="before")
    @classmethod
    def a_list_of_names(cls, value: object) -> list[str]:
        if not isinstance(value, list):
            raise ValueError("it gave no order")
        return [name for name in value if isinstance(name, str)]


# ── Rewriting a part of a draft ───────────────────────────────────────────────────────


class PartOptions(Answer):
    """New versions of a part of a draft, or of selected words, to choose from. Which of
    them are new is the caller's to say: it knows the current one."""

    options: list[str] = Field(default=None, validate_default=True)

    @field_validator("options", mode="before")
    @classmethod
    def a_list_of_texts(cls, value: object) -> list[str]:
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise ValueError('"options" is not a list of strings')
        return [option.strip() for option in value]
