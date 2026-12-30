"""The planner and the page say what the results say."""
import json
from pathlib import Path

import openpyxl
import pytest

from export import group_size, page_data, planner

ROOT = Path(__file__).resolve().parents[1]
RESULTS = json.loads((ROOT / "reports" / "results.json").read_text())


def test_group_size_equals_the_example_in_the_r_manual():
    # ?power.prop.test: power.prop.test(p1 = .50, p2 = .75, power = .90)  =>  n = 76.7
    assert round(group_size(0.50, 0.25, power=0.90), 1) == 76.7


def test_page_data_is_up_to_date():
    assert json.loads((ROOT / "docs" / "data.json").read_text()) == page_data(RESULTS)


def test_the_planner_can_be_written(tmp_path):
    planner({"black": (100, 50), "white": (100, 60)}, tmp_path / "p.xlsx")
    assert openpyxl.load_workbook(tmp_path / "p.xlsx").sheetnames == ["Plan", "Group sizes", "Read"]


def test_excel_and_python_give_the_same_sizes():
    wb = openpyxl.load_workbook(ROOT / "reports" / "test_planner.xlsx", data_only=True)
    if wb["Plan"]["B11"].value is None:
        pytest.skip("a new file has no stored values until Excel opens and saves it")
    grid = wb["Group sizes"]
    for row in grid.iter_rows(min_row=5, max_row=13):
        for cell, head in zip(row[1:6], grid[4][1:6]):
            assert 0 <= cell.value - group_size(row[0].value, head.value / 100) < 1
    read = wb["Read"]
    a, b = read["B5"].value / read["B4"].value, read["B7"].value / read["B6"].value
    assert abs(read["B14"].value - 100 * (b - a)) < 1e-9 and read["B18"].value == "Not worth it"
