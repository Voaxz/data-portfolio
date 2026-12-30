"""Parquet files -> DuckDB: star schema, one row per player and game, scope of the experiment, coin check.

    python src/build.py                    # the months stored in data/games
    python src/build.py 2013-01 2019-10    # chosen months, for example to rehearse on the exploration data
"""
from __future__ import annotations

import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
GAMES = ROOT / "data" / "games"
DB = ROOT / "data" / "ab.duckdb"
SQL = ("01_tables.sql", "02_play.sql", "03_scope.sql", "04_coin.sql", "05_readout.sql")


def run_sql(con: duckdb.DuckDBPyConnection, files: tuple[str, ...] = SQL) -> None:
    """Run the model on whatever the view raw_game holds, so the tests can use a handful of made-up games."""
    for name in files:
        con.execute((ROOT / "sql" / name).read_text(encoding="utf-8"))


def main(months: list[str] | None = None, db: Path = DB) -> None:
    months = months or sorted(p.name for p in GAMES.iterdir() if p.is_dir())
    db.unlink(missing_ok=True)
    with duckdb.connect(str(db)) as con:
        con.execute("create temp view raw_game as " + " union all ".join(
            f"select '{m}' as month, * from read_parquet('{(GAMES / m).as_posix()}/*.parquet')" for m in months))
        run_sql(con)
        report(con)


def report(con: duckdb.DuckDBPyConnection) -> None:
    for month, n_games, players in con.execute(
            "select month, count(*), (select count(*) from dim_player d where d.month = f.month) "
            "from fact_game f group by month order by month").fetchall():
        print(f"\n{month}: {n_games:,} games, {players:,} players")
        for reason, n in con.execute(
                "select 'counted', count(*) from mart_play where month = $m union all "
                "(select reason, count(*) from excluded_play where month = $m group by reason order by 2 desc)", {"m": month}).fetchall():
            print(f"  {reason:26s}{n:>12,}")
        for measure, unit, value, size, passes in con.execute(
                "select measure, unit, value, max_size, passes from mart_coin where month = ?", [month]).fetchall():
            print(f"  {measure:26s}{value:>12.2f} {unit} (limit {size:g}): {'passes' if passes else 'FAILS'}")


if __name__ == "__main__":
    main(sys.argv[1:])
