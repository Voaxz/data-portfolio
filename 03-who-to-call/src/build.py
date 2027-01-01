"""Parquet files -> DuckDB: labelled lines, orders, and one row per customer and month start.

    python src/build.py
"""
from __future__ import annotations

from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
LINES = ROOT / "data" / "lines"
DB = ROOT / "data" / "calls.duckdb"
SQL = ("01_lines.sql", "02_scope.sql", "03_orders.sql", "04_snapshot.sql")


def run_sql(con: duckdb.DuckDBPyConnection, files: tuple[str, ...] = SQL) -> None:
    """Run the model on whatever the view raw_line holds, so the tests can use a handful of made-up lines."""
    for name in files:
        con.execute((ROOT / "sql" / name).read_text(encoding="utf-8"))


def main(db: Path = DB) -> None:
    db.unlink(missing_ok=True)
    with duckdb.connect(str(db)) as con:
        con.execute(f"create temp view raw_line as select * from read_parquet('{LINES.as_posix()}/*.parquet')")
        run_sql(con)
        report(con)


def report(con: duckdb.DuckDBPyConnection) -> None:
    print("From the raw file to customer sales")
    for item, lines, amount in con.execute("select item, lines, amount from mart_bridge order by step, item").fetchall():
        print(f"  {item:48s}{lines:>12,}{amount:>17,.2f}")
    customers, orders = con.execute("select count(distinct customer_id), count(*) from fact_order").fetchone()
    cutoffs, first, last = con.execute("select count(*), min(cutoff), max(cutoff) from dim_cutoff").fetchone()
    print(f"{customers:,} customers, {orders:,} orders, {cutoffs} month starts from {first} to {last}")


if __name__ == "__main__":
    main()
