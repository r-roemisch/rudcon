"""Where an Evaluation runs, and with which key.

An Evaluation never touches the Author's own Rudcon: it works on a copy of the database in a
folder of its own under data/eval/ (docs/SPEC.md, section 16, item 150), and it pays with the
temporary OpenRouter key, TEMP_OPENROUTER_API_KEY in .env. The Author's own key in the same
file is read for one thing only: the round the Author allowed on it after the temporary key
had ended (evals.budget, "The round on the Author's own key"). The key in use is handed to
Rudcon in this process only, as if it were Rudcon's own, with no .env file read at all: it
is never printed, logged or written to a file.
"""

from __future__ import annotations

import os
from pathlib import Path

from rudcon import db, tracing
from rudcon.config import PROJECT_ROOT, get_settings
from rudcon.llm import catalogue

TEMP_KEY = "TEMP_OPENROUTER_API_KEY"
OWN_KEY = "RUDCON_OPENROUTER_API_KEY"
ENV_FILE = PROJECT_ROOT / ".env"
# Everything an Evaluation writes that is not part of the repository: its copies of the
# database, the budget's baseline. data/ is ignored by git.
EVAL_ROOT = PROJECT_ROOT / "data" / "eval"
REAL_DATA = PROJECT_ROOT / "data"


class EvalError(Exception):
    """Something stops the Evaluation before it starts; the message says what to do."""


def read_temp_key(env_file: Path = ENV_FILE) -> str:
    """The temporary key from .env. Only that one line is looked at."""
    value = _read(TEMP_KEY, env_file, "the temporary key lives there")
    if value:
        return value
    raise EvalError(f"{TEMP_KEY} is not set in {env_file.name}; an Evaluation pays only with it.")


def read_own_key(env_file: Path = ENV_FILE) -> str:
    """The Author's own key from .env, for the round the Author allowed on it and nothing
    else. Only that one line is looked at."""
    value = _read(OWN_KEY, env_file, "the Author's own key lives there")
    if value:
        return value
    raise EvalError(f"{OWN_KEY} is not set in {env_file.name}; this round pays only with it.")


def _read(wanted: str, env_file: Path, lives_there: str) -> str:
    try:
        lines = env_file.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError as exc:
        raise EvalError(f"{env_file} was not found; {lives_there}.") from exc
    for raw in lines:
        line = raw.strip()
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        name, sep, value = line.partition("=")
        if not sep or name.strip() != wanted:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        elif " #" in value:
            value = value.split(" #", 1)[0]
        value = value.strip()
        if value:
            return value
    return ""


def point_rudcon_at(data_dir: Path, key: str, models_file: Path | None = None) -> None:
    """Make this process's Rudcon use `data_dir` and the temporary key, and nothing else.

    Every RUDCON_ variable from the shell is dropped and no .env file is read, so neither the
    Author's key nor the Author's data directory can reach Rudcon from here."""
    data_dir = data_dir.resolve()
    if data_dir == REAL_DATA.resolve() or not data_dir.is_relative_to(EVAL_ROOT.resolve()):
        raise EvalError(f"An Evaluation works only in a folder under {EVAL_ROOT}, not {data_dir}.")
    for name in list(os.environ):
        if name.startswith("RUDCON_"):
            del os.environ[name]
    os.environ["RUDCON_ENV_FILE"] = str(data_dir / "no-such.env")
    os.environ["RUDCON_DATA_DIR"] = str(data_dir)
    os.environ["RUDCON_BACKGROUND_JOBS"] = "false"
    os.environ["RUDCON_OPENROUTER_API_KEY"] = key
    if models_file is not None:
        os.environ["RUDCON_MODELS_FILE"] = str(models_file)
    forget_rudcon_state()
    settings = get_settings()
    if settings.real_db_path.resolve() == (REAL_DATA / "rudcon.db").resolve():
        raise EvalError("Rudcon still points at the Author's own database; stopping.")


def forget_rudcon_state() -> None:
    """Close the database and forget cached settings, so the next use reads them again."""
    db.reset()
    get_settings.cache_clear()
    catalogue.load.cache_clear()
    tracing.reset()
