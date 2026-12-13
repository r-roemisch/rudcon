"""An Evaluation run records what it ran on: the Git commit and the version of each prompt
in use, so a difference between two runs can be traced."""

from __future__ import annotations

import re
import shutil

from evals import ran_on, variants
from rudcon import prompt_files, prompt_versions

SHIPPED = {"adapt": "shipped", "suggest": "shipped", "chat": "shipped"}


def test_the_commit_is_named_and_says_when_files_differ_from_it(monkeypatch):
    assert re.fullmatch(r"([0-9a-f]{7,40}(\+changes)?)?", ran_on.commit())
    answers = {"rev-parse": "abc1234", "status": " M src/rudcon/app.py"}
    monkeypatch.setattr(ran_on, "_git", lambda *args: answers[args[0]])
    assert ran_on.commit() == "abc1234+changes"
    answers["status"] = ""
    assert ran_on.commit() == "abc1234"
    answers["rev-parse"] = ""  # no Git here
    assert ran_on.commit() == ""


def test_a_run_on_the_shipped_prompts_has_rudcons_own_versions():
    assert ran_on.prompts(SHIPPED) == prompt_versions.all_tasks()
    assert ran_on.prompts({}) == prompt_versions.all_tasks()


def test_an_improved_prompt_has_a_version_of_its_own_and_leaves_the_others(monkeypatch, tmp_path):
    # Drafting's improved version is the one waiting in evals/prompts; the chat's and the
    # Suggestion run's are written for this test.
    shutil.copy(variants.PROMPTS / "adapt_system.improved.txt", tmp_path)
    for name in ("suggest_system", "chat_system"):
        rules = prompt_files.prompt(name).template + "- One more rule.\n"
        (tmp_path / f"{name}.improved.txt").write_text(rules, encoding="utf-8")
    monkeypatch.setattr(variants, "PROMPTS", tmp_path)
    shipped = ran_on.prompts(SHIPPED)
    for task in ("adapt", "suggest", "chat"):
        improved = ran_on.prompts({**SHIPPED, task: "improved"})
        assert improved[task] != shipped[task]
        assert {k: v for k, v in improved.items() if k != task} == {
            k: v for k, v in shipped.items() if k != task
        }
    # Nothing stays replaced once the versions are read.
    assert ran_on.prompts(SHIPPED) == shipped
