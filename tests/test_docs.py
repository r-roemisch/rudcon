"""The documents a reader starts with stay whole: the README shows the same workflow chart
as docs/WORKFLOW.md, and every link between the documents leads to a file that exists."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DOCUMENTS = [ROOT / "README.md", ROOT / "CONTEXT.md", *sorted((ROOT / "docs").rglob("*.md"))]
# The Evaluation's report, written by `python -m evals report` (evals/README.md). The README
# links to it before the first report is made.
NOT_MADE_YET = {ROOT / "evals" / "report.html", ROOT / "evals" / "REPORT.md"}


def _charts(path: Path) -> list[str]:
    return re.findall(r"```mermaid\n(.*?)```", path.read_text(encoding="utf-8"), re.S)


def test_the_readme_shows_the_workflow_chart_of_docs_workflow():
    assert _charts(ROOT / "README.md")[0] == _charts(ROOT / "docs" / "WORKFLOW.md")[0]


@pytest.mark.parametrize("document", DOCUMENTS, ids=lambda p: str(p.relative_to(ROOT)))
def test_every_link_to_another_file_leads_to_one(document):
    text = re.sub(r"```.*?```", "", document.read_text(encoding="utf-8"), flags=re.S)
    for target in re.findall(r"\]\(([^)\s]+)\)", text):
        if re.match(r"[a-z]+:", target) or target.startswith("#"):
            continue  # a web address, or a place in the same document
        path = (document.parent / target.split("#")[0]).resolve()
        assert path.exists() or path in NOT_MADE_YET, (
            f"{document.name} links to {target}, which does not exist"
        )
