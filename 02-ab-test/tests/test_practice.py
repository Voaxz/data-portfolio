"""The checker for the hand-made part: right answers pass, wrong ones get a useful hint, and no answer is given away.

These tests never read the q*.sql files, so an answer in progress cannot break them.
"""
import json
from pathlib import Path

from check import check, check_r, compare, describe, expected

HERE = Path(__file__).resolve().parents[1] / "my-analysis"
ROWS = [("a", 10, 1.5), ("b", 20, 2.5), ("c", 30, 3.5)]
WANT = describe(ROWS) | {"slips": {describe([("a", 1, 1.5)])["any_order"]: "a known slip"}}


def test_a_right_answer_passes_whatever_the_number_type():
    assert compare([("a", 10.0, 1.5), ("b", 20, 2.501), ("c", 30, 3.5)], WANT).startswith("✓")


def test_wrong_answers_get_the_matching_hint():
    assert "no rows" in compare([], WANT)
    assert "expected 3 columns, got 1" in compare([("a",)], WANT)
    assert "expected 3 rows, got 1" in compare(ROWS[:1], WANT)
    assert "wrong order" in compare(ROWS[::-1], WANT)
    assert "a known slip" in compare([("a", 1, 1.5)], WANT)
    assert compare([("a", 10, 9), ("b", 20, 9), ("c", 30, 9)], WANT).endswith("column 3")
    assert "wrong rows" in compare([("a", 10, 2.5), ("b", 20, 1.5), ("c", 30, 3.5)], WANT)


def test_an_empty_answer_is_not_an_error():
    assert check("q1", "-- only the question\n\n").startswith("·")
    assert check_r("# difference, low, high\n").startswith("·")


def test_the_r_answer_accepts_a_decimal_comma():
    assert check_r("1.5 0.5 2.5") == check_r("1,5  0,5  2,5")
    assert "expected 3 numbers, got 2" in check_r("1.5 0.5")


def test_the_notebook_asks_every_question_and_holds_no_answer():
    cells = json.loads((HERE / "practice.ipynb").read_text(encoding="utf-8"))["cells"]
    code = ["".join(c["source"]) for c in cells if c["cell_type"] == "code"]
    for q in ("q1", "q2", "q3", "q4", "q5"):
        cell, = [c for c in code if f'check("{q}"' in c]
        body = cell.split('"""')[1].strip().splitlines()
        assert all(line.startswith("--") for line in body) and expected(q)["slips"]
    assert all(c.get("outputs", []) == [] for c in cells)
