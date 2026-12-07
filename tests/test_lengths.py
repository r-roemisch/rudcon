"""How long a Piece is, and what keeps it from approval, from the cases the screens share:
tests/length_cases.json is read here and by frontend/src/pieces.test.ts, so the server
and the browser count alike."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from rudcon import channels, lengths

CASES = json.loads((Path(__file__).parent / "length_cases.json").read_text(encoding="utf-8"))


def _expand(value):
    """{"repeat": s, "times": n} stands for s repeated n times."""
    if isinstance(value, dict) and "repeat" in value:
        return value["repeat"] * value["times"]
    if isinstance(value, list):
        return [_expand(item) for item in value]
    return value


def _format(key: str) -> channels.Format:
    found = channels.find_format(*key.split("/"))
    assert found is not None, f"{key} is not a Format"
    return found[1]


@pytest.mark.parametrize("case", CASES["count"], ids=lambda case: case["why"])
def test_counting(case):
    assert lengths.count(_expand(case["text"]), case["unit"]) == case["length"]


@pytest.mark.parametrize("case", CASES["problems"], ids=lambda case: case["why"])
def test_what_keeps_a_piece_from_approval(case):
    fmt = _format(f"{case['channel']}/{case['format']}")
    fields = {key: _expand(value) for key, value in case["fields"].items()}
    assert lengths.problems(fmt, fields) == case["problems"]


def test_the_formats_the_screens_are_tested_with_are_the_real_ones():
    for key, data in CASES["formats"].items():
        assert channels.format_data(_format(key)) == data, f"update {key} in length_cases.json"
