"""The report's table of search set-ups: each beside today's search, and what it advises."""

from __future__ import annotations

from evals import report
from evals.report_search import _by_chance


def _row(case: int, setup: str | None, rank: int | None, cost: float = 0.0) -> dict:
    return {
        "part": "A",
        "case_id": f"A-{case:03d}",
        "model": None,
        "variant": setup,
        "status": "done",
        "checked": True,
        "passed": bool(rank),
        "seconds": 3.0 if setup else 1.0,
        "cost": {"total_usd": cost, "rudcon_usd": cost, "grader_usd": 0.0, "calls": 1},
        "scores": {"rank": rank, "hit": bool(rank), "near_hit": bool(rank),
                   "same_document": True},
    }  # fmt: skip


def _rows() -> list[dict]:
    """Twenty questions. Today finds 18, twelve of them only in third place. Reordered moves
    those twelve to first place and finds one more; reworded loses two."""
    today = [_row(n, None, 3 if n < 12 else 1) for n in range(18)]
    today += [_row(18, None, None), _row(19, None, None)]
    reordered = [_row(n, "reordered", 1, 0.0005) for n in range(19)]
    reordered += [_row(19, "reordered", None, 0.0005)]
    reworded = [_row(n, "reworded", 3 if n < 12 else 1, 0.0001) for n in range(16)]
    reworded += [_row(n, "reworded", None, 0.0001) for n in range(16, 20)]
    return today + reordered + reworded


def test_there_is_no_table_while_only_todays_search_was_measured():
    only_today = [r for r in _rows() if r["variant"] is None]
    assert report.search_setups_table(only_today) == []
    assert report.search_setups_html([]) == "" and report.search_setups_markdown([]) == []
    assert report.search_advice([]) == []


def test_each_setup_stands_beside_todays_with_what_moved():
    today, reworded, reordered = report.search_setups_table(_rows())
    assert [e["setup"] for e in (today, reworded, reordered)] == ["today", "reworded", "reordered"]
    assert (today["first"], today["hit"], today["n"]) == (0.3, 0.9, 20) and "higher" not in today
    assert (reordered["first"], reordered["hit"]) == (0.95, 0.95)
    assert (reordered["higher"], reordered["lower"], reordered["beats_today"]) == (13, 0, True)
    assert (reworded["higher"], reworded["lower"]) == (0, 2)
    assert not reworded["beats_today"] and not reworded["worse_than_today"]  # 2 of 20: chance


def test_more_than_chance_is_a_sign_test():
    assert _by_chance(0, 0) == 1.0
    assert _by_chance(16, 2) < 0.01 < _by_chance(3, 10)
    assert _by_chance(5, 5) == 1.0


def test_the_advice_names_the_setup_that_beats_todays_and_how_to_switch_it_on():
    table = report.search_setups_table(_rows())
    first, second = report.search_advice(table, "anthropic/claude-haiku-5.5")
    assert "put in order by a small Model (Claude Haiku 5.5)" in first
    assert "came first for 95% of questions (30% today)" in first
    assert "higher than today's for 13 questions and lower for 0" in first
    assert "RUDCON_SEARCH_REORDER=true in .env" in first and "REWORD" not in first
    assert "did not beat today's search" in second and "It stays off." in second


def test_the_table_is_in_the_page_and_part_a_counts_todays_search_only():
    rows = _rows()
    table = report.search_setups_table(rows)
    html = report.search_setups_html(table)
    assert "<h2>Search set-ups</h2>" in html and "Reordered" in html
    lines = report.search_setups_markdown(table)
    assert "| Reordered | 95% | 95% | 100% | 13 | 0 | $0.0005 | 3.0 | 20 |" in lines
    part = report.summarise(rows, {})["A"]
    assert part.scores[0].shown == "90%" and part.cases == 20
    assert [r["case_id"] for r in part.failed] == ["A-018", "A-019"]
