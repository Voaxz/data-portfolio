"""The stored data and the finished database. The database tests are skipped until src/build.py has run."""
import json
import re
from pathlib import Path

import duckdb
import pyarrow.parquet as pq
import pytest

from fetch import SLICES

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "ab.duckdb"
SOURCE = json.loads((ROOT / "data" / "source.json").read_text())
TEST_MONTH, OLD_MONTH = "2019-11", "2013-01"


@pytest.fixture(scope="module")
def con():
    if not DB.exists():
        pytest.skip("run src/build.py first")
    with duckdb.connect(str(DB), read_only=True) as c:
        yield c


def test_the_old_month_is_the_published_file():
    # Both values are published by the source: counts.txt and sha256sums.txt on database.lichess.org
    assert SOURCE[OLD_MONTH]["games"] == 121_332
    assert SOURCE[OLD_MONTH]["sha256"] == "aa40b3671fa3cf1072eb182892cd90b0e1e003a4a5943492f64b77e7f3fd1635"


def test_the_test_slice_is_the_one_in_the_plan():
    assert SOURCE[TEST_MONTH]["bytes"] == SLICES[TEST_MONTH] == 1_250_000_000
    assert "first 1,250,000,000 bytes" in (ROOT / "PLAN.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("month", [OLD_MONTH, TEST_MONTH])
def test_files_hold_every_game_and_no_text(month):
    files = [pq.ParquetFile(f) for f in sorted((ROOT / "data" / "games" / month).glob("*.parquet"))]
    assert sum(f.metadata.num_rows for f in files) == SOURCE[month]["games"]
    # numbers and yes/no only: there is no column that could hold a user name or a link
    assert {str(field.type) for f in files for field in f.schema_arrow} <= {"int8", "int16", "int32", "bool"}


def test_every_game_gives_two_rows_and_one_point(con):
    games, scored = con.execute("select count(*), count(white_score) from fact_game").fetchone()
    assert con.execute("select count(*), sum(score) from play").fetchone() == (2 * games, scored)


def test_nothing_is_lost(con):
    n = {t: con.execute(f"select count(*) from {t}").fetchone()[0] for t in ("play", "mart_play", "excluded_play")}
    assert n["mart_play"] + n["excluded_play"] == n["play"]
    assert con.execute("select count(*) from excluded_play where reason is null").fetchone() == (0,)


def test_the_draw_is_fair_in_2019_and_was_not_in_2013(con):
    coin = {(m, k): ok for m, k, ok in con.execute("select month, measure, passes from mart_coin").fetchall()}
    assert len(coin) == 6
    assert all(ok for (m, _), ok in coin.items() if m == TEST_MONTH)
    assert not any(ok for (m, _), ok in coin.items() if m == OLD_MONTH)


def test_readme_numbers_match_the_database(con):
    def one(sql: str):
        return con.execute(sql).fetchone()[0]

    coin = {(m, k): v for m, k, v in con.execute("select month, measure, value from mart_coin").fetchall()}
    new = f"month = '{TEST_MONTH}'"
    gap = dict(con.execute(f"select prev_color, rating_gap from mart_coin_detail where {new}").fetchall())
    disorder = one(f"""select max(ahead) from (select epoch(max(started_at) over (order by game_id) - started_at) as ahead
                       from fact_game where {new})""")
    want = {
        "games": f"{SOURCE[TEST_MONTH]['games']:,}",
        "rows": f"{one(f'select count(*) from play where {new}'):,}",
        "counted": f"{one(f'select count(*) from mart_play where {new}'):,}",
        "rematch": f"{one(f'''select count(*) from excluded_play where {new} and reason = 'same opponent as before' '''):,}",
        "after_white": f"{gap['white']:+.1f}", "after_black": f"{gap['black']:+.1f}", "disorder": f"{disorder:.0f}",
        "draw_low": f"{one(f'''select white_share from mart_draw where {new} and prev_color = 'white' and opponent_prev_color = 'black' '''):.0f}",
    }
    for key, measure in (("rating", "rating gap"), ("prev", "previous win gap"), ("regular", "one-sided regulars")):
        want[key + "_new"], want[key + "_old"] = f"{coin[TEST_MONTH, measure]:.2f}", f"{coin[OLD_MONTH, measure]:.2f}"
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert dict(re.findall(r"<!--n:(\w+)-->([+-]?[\d.,]*\d)", text)) == want
