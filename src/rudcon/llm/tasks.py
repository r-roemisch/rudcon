"""The tasks Models do, and which Model does each.

A task's Model comes from the catalogue's [tasks] until the Author changes it on the Models
page; the change is kept in the database. Temperature, effort and length limit are per
task, and apply only where the Model allows them.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from rudcon import settings_store
from rudcon.errors import RudconError
from rudcon.llm.catalogue import ModelSpec, load


@dataclass(frozen=True, slots=True)
class Task:
    key: str
    name: str
    kind: str
    what: str
    # The longest answer allowed by default, in tokens. None for Models that write nothing.
    max_tokens: int | None


TASKS: tuple[Task, ...] = (
    Task("suggest", "Suggestions and Sharpen", "language",
         "Proposes Ideas, and sharpens vague ones.", 4000),
    Task("chat", "Chat", "language",
         "Talks with you beside the Core text.", 3000),
    Task("adapt", "Adapting", "language",
         "Drafts each Piece from a Core text.", 3000),
    Task("judge", "Judge", "decision",
         "Assesses Ideas, finished Core texts and Pieces against your Criteria.", None),
    Task("second_opinion", "Second opinions", "language",
         "Gives its own level and a written reason for one Criterion.", 1200),
    Task("embedding", "Search by meaning", "embedding",
         "Turns Knowledge base passages and searches into vectors.", None),
)  # fmt: skip

BY_KEY = {task.key: task for task in TASKS}

MAX_TOKENS_RANGE = (64, 64_000)
TEMPERATURE_RANGE = (0.0, 2.0)


class UnknownTask(RudconError):
    status = 404
    code = "not_found"


@dataclass(frozen=True, slots=True)
class TaskSetting:
    task: Task
    model: ModelSpec
    # None: the Model's own default. Only sent when the Model accepts a temperature.
    temperature: float | None
    # None: the Model's own default. Only sent when the Model accepts this level.
    effort: str | None
    max_tokens: int | None
    changed: bool  # whether the Author changed anything from the catalogue's default


def task_or_404(key: str) -> Task:
    task = BY_KEY.get(key)
    if task is None:
        raise UnknownTask(f"Rudcon has no task called {key!r}.")
    return task


def _key(task: Task) -> str:
    return f"task:{task.key}"


def setting(db: Session, key: str) -> TaskSetting:
    """The Model and settings a task uses now."""
    task = task_or_404(key)
    catalogue = load()
    stored = settings_store.get(db, _key(task)) or {}
    model = catalogue.models.get(stored.get("model", ""))
    if model is None or model.kind != task.kind:
        model = catalogue.models[catalogue.defaults[task.key]]
    temperature = stored.get("temperature") if model.temperature else None
    effort = stored.get("effort") if stored.get("effort") in model.efforts else None
    max_tokens = stored.get("max_tokens") or task.max_tokens
    return TaskSetting(
        task=task,
        model=model,
        temperature=temperature,
        effort=effort,
        max_tokens=max_tokens if task.kind == "language" else None,
        changed=bool(stored),
    )


def change(
    db: Session,
    key: str,
    *,
    model: str | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
    clear_temperature: bool = False,
    effort: str | None = None,
    clear_effort: bool = False,
) -> TaskSetting:
    """Change a task's Model or settings. Raises RudconError, in plain words, when the
    change does not fit the task or the Model."""
    task = task_or_404(key)
    catalogue = load()
    stored = dict(settings_store.get(db, _key(task)) or {})
    if model is not None:
        spec = catalogue.models.get(model)
        if spec is None:
            raise RudconError(f"{model} is not in the Model catalogue.", code="invalid_input",
                              status=422)  # fmt: skip
        if spec.kind != task.kind:
            raise RudconError(
                f"{task.name} needs a {task.kind} Model; {spec.name} is a {spec.kind} Model.",
                code="invalid_input",
                status=422,
            )
        stored["model"] = spec.id
        if not spec.temperature:
            stored.pop("temperature", None)
        if stored.get("effort") not in spec.efforts:
            stored.pop("effort", None)
    current = (
        catalogue.models.get(stored.get("model", ""))
        or catalogue.models[catalogue.defaults[task.key]]
    )
    if clear_temperature:
        stored.pop("temperature", None)
    elif temperature is not None:
        if not current.temperature:
            raise RudconError(f"{current.name} does not accept a temperature setting.",
                              code="invalid_input", status=422)  # fmt: skip
        low, high = TEMPERATURE_RANGE
        if not low <= temperature <= high:
            raise RudconError(f"Temperature goes from {low:g} to {high:g}.", code="invalid_input",
                              status=422)  # fmt: skip
        stored["temperature"] = round(float(temperature), 2)
    if clear_effort:
        stored.pop("effort", None)
    elif effort is not None:
        if not current.efforts:
            raise RudconError(f"{current.name} takes no effort setting.", code="invalid_input",
                              status=422)  # fmt: skip
        if effort not in current.efforts:
            raise RudconError(
                f"{current.name} takes the effort {', '.join(current.efforts)}, not {effort!r}.",
                code="invalid_input",
                status=422,
            )
        stored["effort"] = effort
    if max_tokens is not None:
        if task.kind != "language":
            raise RudconError(f"{task.name} has no length limit.", code="invalid_input",
                              status=422)  # fmt: skip
        low, high = MAX_TOKENS_RANGE
        if not low <= max_tokens <= high:
            raise RudconError(f"The length limit goes from {low:,} to {high:,} tokens.",
                              code="invalid_input", status=422)  # fmt: skip
        stored["max_tokens"] = int(max_tokens)
    settings_store.put(db, _key(task), stored)
    return setting(db, key)
