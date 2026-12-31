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


def result_numbers(r: dict) -> dict[str, str]:
    """README tag -> text, from reports/results.json."""
    want = {"plays": f"{r['plays']:,}", "easier": f"{10 * r['easier_match']['value']:.0f}", "easier_high": f"{10 * r['easier_match']['high']:.0f}",
            "after_win": f"{r['dashboard']['after_win']:.1f}", "after_loss": f"{r['dashboard']['after_loss']:.1f}",
            "predicted": f"{r['predicted_by_dashboard']:+.2f}",
            "hidden": f"{r['hidden_black_leavers']:.1f}", "step": f"{r['effect']['win']['value']:.1f}",
            "aa_game": f"{r['false_alarms']['by_game']:.0f}", "aa_player": f"{r['false_alarms']['by_player']:.0f}"}
    backup, parts = r["backups"], {f"{k}: {v}": tag for k, v, tag in (
        ("prev_color", "none", "p_none"), ("prev_color", "black", "p_black"), ("prev_color", "white", "p_white"),
        ("time_control", "60+0", "t1"), ("time_control", "120+1", "t2"), ("time_control", "180+0", "t3"),
        ("time_control", "180+2", "t4"), ("time_control", "300+0", "t5"), ("time_control", "300+3", "t6"))}

    def signed(v: float) -> str:
        return "0.00" if abs(v) < 0.005 else f"{v:+.2f}"

    for tag, e in (("win", r["effect"]["win"]), ("again", r["effect"]["again"]), ("day", r["next_day"]), ("e_main", r["easier_match"]),
                   ("e_two", backup["clustered by player and game"]["easier"]), ("e_opp", backup["opponent's previous colour added"]["easier"]),
                   ("e_elo", backup["own rating added"]["easier"]), ("e_gap", r["opponent_100_stronger"]["easier"]),
                   *((tag, r["slices"][part]["again"]) for part, tag in parts.items())):
        want |= {tag: signed(e["value"]), tag + "_low": signed(e["low"]), tag + "_high": signed(e["high"])}
    return want


def test_the_main_estimate_can_be_redone_from_the_readout_table(con):
    # weight of a stratum = n_white x n_black / n, as in PLAN.md
    win, again = con.execute("""
        with s as (select stratum, sum(plays) filter (where color = 'white') as nw, sum(plays) filter (where color = 'black') as nb,
                          sum(wins)  filter (where color = 'white') / nw - sum(wins)  filter (where color = 'black') / nb as d_win,
                          sum(again) filter (where color = 'white') / nw - sum(again) filter (where color = 'black') / nb as d_again
                   from mart_readout where month = ? group by stratum)
        select 100 * sum(d_win * nw * nb / (nw + nb)) / sum(nw * nb / (nw + nb)),
               100 * sum(d_again * nw * nb / (nw + nb)) / sum(nw * nb / (nw + nb)) from s""", [TEST_MONTH]).fetchone()
    r = json.loads((ROOT / "reports" / "results.json").read_text())
    assert abs(win - r["effect"]["win"]["value"]) < 1e-3 and abs(again - r["effect"]["again"]["value"]) < 1e-3


def test_the_words_of_the_readme_fit_the_numbers():
    r = json.loads((ROOT / "reports" / "results.json").read_text())
    implied = 10 * r["predicted_by_dashboard"] / r["effect"]["win"]["value"]
    assert 0.17 < r["easier_match"]["value"] / implied < 0.23          # "about a fifth"
    assert 0.55 < r["easier_match"]["high"] / implied < 0.605          # "at most three fifths"
    assert 0.25 < r["easier_match"]["high"] < 0.35                     # "any limit above about 3" per 1,000
    assert r["decision"] == "do not spend effort"


def test_the_fake_test_behaves_as_promised():
    alarms = json.loads((ROOT / "reports" / "results.json").read_text())["false_alarms"]
    assert alarms["splits"] == 1000 and 3.5 <= alarms["by_player"] <= 6.5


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
    results = json.loads((ROOT / "reports" / "results.json").read_text())
    unseen = results["hidden_black_leavers"] / 100
    black = one(f"select count(*) from mart_play where {new} and color = 'black'")
    want["hidden_cases"] = f"{round(unseen / (1 - unseen) * black, -2):,.0f}"
    want |= result_numbers(results)
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert dict(re.findall(r"<!--n:(\w+)-->([+-]?[\d.,]*\d)", text)) == want
