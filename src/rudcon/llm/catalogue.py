"""The Model catalogue: models.toml at the repository root.

It lists every Model the Models page offers, with its kind, maker, price and the effort
levels it accepts, and names the Model each task uses until the Author changes it. A
catalogue with a mistake in it is refused with a message that says where the mistake is.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from rudcon.config import PROJECT_ROOT, get_settings
from rudcon.errors import RudconError

KINDS = ("language", "decision", "embedding")
TIERS = ("small", "mid", "strong")
PROVIDERS = ("openrouter",)
# OpenRouter's effort levels, from no thinking to the most: how much a Model may think
# before it answers (its `reasoning.effort`).
EFFORTS = ("none", "minimal", "low", "medium", "high", "xhigh", "max")


class CatalogueError(RudconError):
    status = 500
    code = "catalogue"


@dataclass(frozen=True, slots=True)
class ModelSpec:
    id: str
    name: str
    maker: str
    kind: str
    tier: str
    provider: str
    price_in: float
    price_out: float
    temperature: bool
    note: str = ""
    # The effort levels the Model accepts, in EFFORTS order; empty when it takes none.
    efforts: tuple[str, ...] = ()
    # OpenRouter's level when none is sent, or "" when OpenRouter does not say it thinks.
    default_effort: str = ""


@dataclass(frozen=True, slots=True)
class Catalogue:
    models: dict[str, ModelSpec]
    defaults: dict[str, str]

    def of_kind(self, kind: str) -> list[ModelSpec]:
        return [spec for spec in self.models.values() if spec.kind == kind]


def catalogue_path() -> Path:
    return get_settings().models_file or PROJECT_ROOT / "models.toml"


def _problem(path: Path, message: str) -> CatalogueError:
    return CatalogueError(f"The Model catalogue {path.name} has a mistake: {message}")


def parse(path: Path) -> Catalogue:
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise CatalogueError(f"The Model catalogue is missing: {path} was not found.") from exc
    except tomllib.TOMLDecodeError as exc:
        raise _problem(path, str(exc)) from exc

    models: dict[str, ModelSpec] = {}
    for number, entry in enumerate(raw.get("models", []), start=1):
        where = f"Model number {number}"
        try:
            spec = ModelSpec(
                id=str(entry["id"]).strip(),
                name=str(entry["name"]).strip(),
                maker=str(entry["maker"]).strip(),
                kind=str(entry["kind"]),
                tier=str(entry.get("tier", "mid")),
                provider=str(entry.get("provider", "openrouter")),
                price_in=float(entry["price_in"]),
                price_out=float(entry.get("price_out", 0.0)),
                temperature=bool(entry.get("temperature", False)),
                note=str(entry.get("note", "")),
                efforts=_efforts(entry.get("efforts", [])),
                default_effort=str(entry.get("default_effort", "")),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise _problem(path, f"{where} lacks {exc} or has a wrong value.") from exc
        if not spec.id or not spec.name:
            raise _problem(path, f"{where} needs an id and a name.")
        if spec.kind not in KINDS:
            raise _problem(path, f"{spec.id} has kind {spec.kind!r}; use {', '.join(KINDS)}.")
        if spec.tier not in TIERS:
            raise _problem(path, f"{spec.id} has tier {spec.tier!r}; use {', '.join(TIERS)}.")
        if spec.provider not in PROVIDERS:
            raise _problem(
                path, f"{spec.id} names provider {spec.provider!r}; only openrouter works so far."
            )
        unknown = [level for level in spec.efforts if level not in EFFORTS]
        if unknown:
            raise _problem(
                path, f"{spec.id} names the effort {unknown[0]!r}; use {', '.join(EFFORTS)}."
            )
        if spec.efforts and spec.kind != "language":
            raise _problem(path, f"{spec.id} is a {spec.kind} Model; only language Models "
                                 "take an effort.")  # fmt: skip
        if spec.default_effort and spec.default_effort not in spec.efforts:
            raise _problem(
                path,
                f"{spec.id} has the default effort {spec.default_effort!r}, which is "
                "not among its efforts.",
            )
        if spec.price_in < 0 or spec.price_out < 0:
            raise _problem(path, f"{spec.id} has a negative price.")
        if spec.id in models:
            raise _problem(path, f"{spec.id} is listed twice.")
        models[spec.id] = spec

    from rudcon.llm.tasks import TASKS  # the tasks know their kind; avoids an import cycle

    defaults = {str(key): str(value) for key, value in raw.get("tasks", {}).items()}
    for task in TASKS:
        model_id = defaults.get(task.key)
        if model_id is None:
            raise _problem(path, f"[tasks] names no Model for {task.key}.")
        spec = models.get(model_id)
        if spec is None:
            raise _problem(
                path, f"[tasks] gives {task.key} the Model {model_id}, which is not listed."
            )
        if spec.kind != task.kind:
            raise _problem(
                path, f"[tasks] gives {task.key} a {spec.kind} Model; it needs a {task.kind} Model."
            )
    return Catalogue(models=models, defaults=defaults)


def _efforts(raw) -> tuple[str, ...]:
    """The levels as listed, in EFFORTS order; unknown ones are kept so they can be named."""
    if not isinstance(raw, list):
        raise TypeError("efforts")
    levels = [str(level) for level in raw]
    known = [level for level in EFFORTS if level in levels]
    return (*known, *[level for level in levels if level not in EFFORTS])


@lru_cache
def load() -> Catalogue:
    """The catalogue, read once. Raises CatalogueError when it has a mistake."""
    return parse(catalogue_path())
