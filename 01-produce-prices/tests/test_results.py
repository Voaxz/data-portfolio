"""Checks on the finished database: skipped when it has not been built yet."""
import json
import re
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "prices.duckdb"
pytestmark = pytest.mark.skipif(not DB.exists(), reason="run src/build.py, src/forecast.py and src/export.py first")


@pytest.fixture(scope="module")
def con():
    with duckdb.connect(str(DB), read_only=True) as c:
        yield c


def test_weekly_price_is_the_median_of_the_days(con):
    f = con.execute("select day, product_id, mid from fact_price where product_id in (126, 159, 1596)").df()
    f["week"] = f["day"] - pd.to_timedelta(f["day"].dt.day_of_week, unit="D")
    want = f.groupby(["product_id", "week"])["mid"].median().reset_index()
    got = con.execute("select product_id, week, price from mart_weekly where product_id in (126, 159, 1596) order by 1, 2").df()
    assert np.allclose(want["mid"], got["price"])


def test_yearly_inflation_by_hand(con):
    p = con.execute("select week, product_id, price from mart_weekly").df().pivot(index="week", columns="product_id", values="price")
    week = pd.Timestamp("2025-06-02")
    ratio = (p.loc[week] / p.loc[week - pd.Timedelta(364, "D")]).dropna()
    got = con.execute("select yoy from mart_market where week = '2025-06-02'").fetchone()[0]
    assert np.isclose(np.exp(np.log(ratio).mean()) - 1, got)


def test_wrong_bulletins_are_public_holidays(con):
    days = {str(d[0]) for d in con.execute("select distinct day from excluded_price where reason = 'bad bulletin'").fetchall()}
    assert days == {"2017-05-01", "2017-09-01", "2018-10-29", "2020-05-01"}


def test_nothing_is_lost(con):
    log = dict(con.execute("select step, n from build_log").fetchall())
    kept, dropped = (con.execute(f"select count(*) from {t}").fetchone()[0] for t in ("fact_price", "excluded_price"))
    assert kept + dropped == log["rows_kept"] == log["rows_read"] - log["duplicates"] - log["missing_or_zero"]


def test_intervals_hold_what_they_promise(con):
    cover = con.execute("select interval_coverage from model_scores").df()["interval_coverage"]
    assert cover.between(0.74, 0.86).all()


def test_readme_numbers_match_the_results():
    r = json.loads((ROOT / "reports" / "results.json").read_text())
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    found = dict(re.findall(r"<!--n:(\w+)-->([\d.,]+)", text))
    want = {"season": f"{r['season_median']:.1f}", "triple": str(r["season_over3"]), "spread": f"{r['spread']:.1f}",
            "rule": f"{100 * r['rule']['rule']:.1f}", "perfect": f"{100 * r['rule']['perfect']:.1f}",
            "prices": f"{r['prices']:,}", "days": f"{r['days']:,}",
            "naive4": f"{100 * r['scores']['4']['no_change']:.0f}", "model4": f"{100 * r['scores']['4']['model']:.0f}",
            "naive8": f"{100 * r['scores']['8']['no_change']:.0f}", "model8": f"{100 * r['scores']['8']['model']:.0f}"}
    assert found == want
