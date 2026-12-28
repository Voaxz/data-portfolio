"""Check the SQL answers in this folder without showing the solution.

    python my-analysis/check.py            # all questions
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
DB = HERE.parent / "data" / "prices.duckdb"


def canonical(rows: list[tuple], ordered: bool) -> str:
    """Fingerprint of a result: numbers rounded to 2 decimals, dates as text, order kept only if it matters."""
    def cell(v):
        if isinstance(v, (dt.date, dt.datetime)):
            return v.isoformat()[:10]
        return v if isinstance(v, str) or v is None else f"{float(v):.2f}"

    lines = ["|".join(str(cell(v)) for v in row) for row in rows]
    return hashlib.sha256("\n".join(lines if ordered else sorted(lines)).encode()).hexdigest()


def check(name: str, sql: str | None = None) -> str:
    """Check one answer: the text given, or the saved file."""
    want = json.loads((HERE / "expected.json").read_text())[name]
    sql = (HERE / f"{name}.sql").read_text(encoding="utf-8") if sql is None else sql
    if not re.sub(r"--.*", "", sql).strip(" \n;"):
        return "·  not written yet"
    try:
        with duckdb.connect(str(DB), read_only=True) as con:
            rows = con.execute(sql).fetchall()
    except duckdb.Error as err:
        return f"✗  SQL error: {str(err).splitlines()[0]}"
    if not rows:
        return "✗  the query returned no rows; check the filter"
    if len(rows[0]) != want["columns"]:
        return f"✗  expected {want['columns']} columns, got {len(rows[0])}"
    if len(rows) != want["rows"]:
        return f"✗  expected {want['rows']} rows, got {len(rows)}"
    if canonical(rows, want["ordered"]) != want["sha256"]:
        same_values = canonical(rows, False) == want.get("sha256_any_order")
        return "✗  right values, wrong order" if same_values else "✗  right shape, but some values differ"
    return "✓  correct"


def main() -> int:
    names = sys.argv[1:] or sorted(json.loads((HERE / "expected.json").read_text()))
    results = {n: check(n) for n in names}
    for n, r in results.items():
        print(f"{n}  {r}")
    return int(any(r.startswith("✗") for r in results.values()))


if __name__ == "__main__":
    raise SystemExit(main())
