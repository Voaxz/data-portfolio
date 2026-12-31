"""Check the answers in this folder without showing the solution.

    python my-analysis/check.py            # everything
    python my-analysis/check.py q1         # one question
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent
DB = HERE.parent / "data" / "ab.duckdb"


def cell(v) -> str:
    """One value as text: numbers with 2 decimals, dates as yyyy-mm-dd."""
    if isinstance(v, (dt.date, dt.datetime)):
        return v.isoformat()[:10]
    return v.strip() if isinstance(v, str) else "null" if v is None else f"{float(v):.2f}"


def fingerprint(lines: list[str]) -> str:
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


def describe(rows: list[tuple]) -> dict:
    """What expected.json stores about a result: its shape and fingerprints, never the values."""
    text = [[cell(v) for v in row] for row in rows]
    lines = ["|".join(row) for row in text]
    return {"rows": len(rows), "columns": len(rows[0]), "result": fingerprint(lines), "any_order": fingerprint(sorted(lines)),
            "by_column": [fingerprint(sorted(col)) for col in zip(*text, strict=True)]}


def compare(rows: list[tuple], want: dict) -> str:
    """A tick, or the most useful hint that does not give the answer away."""
    if not rows:
        return "✗  the query returned no rows; check the filter"
    got = describe(rows)
    if got["columns"] != want["columns"]:
        return f"✗  expected {want['columns']} columns, got {got['columns']}"
    if got["result"] == want["result"]:
        return "✓  correct"
    if got["any_order"] in want["slips"]:
        return f"✗  {want['slips'][got['any_order']]}"
    if got["rows"] != want["rows"]:
        return f"✗  expected {want['rows']} rows, got {got['rows']}"
    if got["any_order"] == want["any_order"]:
        return "✗  right values, wrong order"
    wrong = [str(i) for i, (a, b) in enumerate(zip(got["by_column"], want["by_column"], strict=True), 1) if a != b]
    return f"✗  right shape; look again at column {' and '.join(wrong)}" if wrong else "✗  right numbers, but in the wrong rows"


def expected(name: str) -> dict:
    return json.loads((HERE / "expected.json").read_text(encoding="utf-8"))[name]


def check(name: str, sql: str | None = None) -> str:
    """Check one SQL answer: the text given, or the saved file."""
    sql = (HERE / f"{name}.sql").read_text(encoding="utf-8") if sql is None else sql
    if not re.sub(r"--.*", "", sql).strip(" \t\r\n;"):
        return "·  not written yet"
    try:
        with duckdb.connect(str(DB), read_only=True) as con:
            rows = con.execute(sql).fetchall()
    except duckdb.Error as err:
        return f"✗  SQL error: {str(err).splitlines()[0]}"
    return compare(rows, expected(name))


def check_r(text: str | None = None) -> str:
    """Check the three numbers from R: difference, low end, high end. A decimal comma is fine."""
    text = (HERE / "r_result.txt").read_text(encoding="utf-8") if text is None else text
    numbers = re.findall(r"[-+]?\d+(?:[.,]\d+)?", re.sub(r"#.*", "", text))
    if not numbers:
        return "·  not written yet"
    if len(numbers) != 3:
        return f"✗  expected 3 numbers, got {len(numbers)}"
    return compare([tuple(round(float(n.replace(",", ".")), 1) for n in numbers)], expected("r"))


def main() -> int:
    names = sys.argv[1:] or ["q1", "q2", "q3", "q4", "q5", "r"]
    results = {n: check_r() if n == "r" else check(n) for n in names}
    for n, r in results.items():
        print(f"{n:3s} {r}")
    return int(any(r.startswith("✗") for r in results.values()))


if __name__ == "__main__":
    raise SystemExit(main())
