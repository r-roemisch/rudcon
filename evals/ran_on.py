"""What a run ran on: the Git commit of the code, and the version of each prompt in use.

Both go into the run's results file, so that a difference between two runs can be traced
to a change in the code or in what a Model was told. The version of a prompt is Rudcon's
own (rudcon.prompt_versions) for the shipped one; for an improved one from evals/prompts
it also covers that file's text.
"""

from __future__ import annotations

import hashlib
import subprocess
from contextlib import ExitStack
from pathlib import Path

from evals import variants
from rudcon import prompt_versions

ROOT = Path(__file__).resolve().parent.parent
# The prompts that have an improved version, and how each is put in place for a run.
_SWAPS = {
    "adapt": (variants.adapt_prompt, "adapt_system"),
    "suggest": (variants.suggest_prompt, "suggest_system"),
    "chat": (variants.chat_prompt, "chat_system"),
}


def _git(*args: str) -> str:
    try:
        done = subprocess.run(
            ["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=10, check=False
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


def commit() -> str:
    """The commit the code is at, as "c02409b", with "+changes" when files Git follows
    differ from it. "" where there is no Git."""
    head = _git("rev-parse", "--short", "HEAD")
    if not head:
        return ""
    changed = _git("status", "--porcelain", "--untracked-files=no")
    return head + ("+changes" if changed else "")


def prompts(chosen: dict[str, str]) -> dict[str, str]:
    """The version of every task's instructions as this run uses them. `chosen` says, for
    the prompts that have an improved version, which one the run uses: "shipped" or
    "improved"."""
    with ExitStack() as stack:
        for task, (swap, _file) in _SWAPS.items():
            stack.enter_context(swap(chosen.get(task, "shipped")))
        versions = prompt_versions.all_tasks()
    for task, (_swap, file) in _SWAPS.items():
        if chosen.get(task, "shipped") == "improved":
            text = variants.improved(file).template
            both = f"{versions[task]}\0{text}".encode()
            versions[task] = hashlib.sha256(both).hexdigest()[:12]
    return versions
