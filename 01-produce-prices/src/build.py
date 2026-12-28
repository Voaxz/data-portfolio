"""Raw bulletins -> clean DuckDB database (star schema + weekly mart).

    python src/build.py
"""
from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
DB = ROOT / "data" / "prices.duckdb"
CATALOGUE = ROOT / "data" / "products.csv"
RECODES = ROOT / "data" / "recodes.csv"      # the market renames products; without this the main tomato series ends in 2025


def load_raw(raw: Path = RAW) -> pd.DataFrame:
    rows = []
    for file in sorted(raw.glob("*.jsonl")):
        with file.open(encoding="utf-8") as fh:
            for line in fh:
                rec = json.loads(line)
                rows += [(rec["day"], *r) for r in rec["rows"]]
    cols = ["day", "product_id", "name", "kind", "unit", "low", "mid", "high"]
    df = pd.DataFrame(rows, columns=cols)
    df["day"] = pd.to_datetime(df["day"])
    df["name"] = df["name"].str.split().str.join(" ")
    return df


def clean(df: pd.DataFrame, recodes: dict[int, int] | None = None) -> tuple[pd.DataFrame, dict[str, int]]:
    """Join renamed products, drop rows that cannot be a price, count what was dropped and why."""
    log = {"rows_read": len(df)}
    df = df.assign(product_id=df["product_id"].replace(recodes or {}))
    df = df.drop_duplicates(["day", "product_id"], keep="last")
    log["duplicates"] = log["rows_read"] - len(df)
    bad = df[["low", "high"]].isna().any(axis=1) | (df["low"] <= 0) | (df["high"] <= 0)
    log["missing_or_zero"] = int(bad.sum())
    df = df[~bad].copy()
    swapped = df["low"] > df["high"]
    log["low_high_swapped"] = int(swapped.sum())
    df.loc[swapped, ["low", "high"]] = df.loc[swapped, ["high", "low"]].to_numpy()
    df["mid"] = (df["low"] + df["high"]) / 2
    log["rows_kept"] = len(df)
    return df, log


def reverted_spike(df: pd.DataFrame, factor: float = 1.8, max_gap: int = 10) -> pd.Series:
    """True where a price leaves both neighbouring bulletins by more than `factor` in the same direction."""
    g = df.groupby("product_id")
    before, after = g["mid"].shift(1), g["mid"].shift(-1)
    near = ((df["day"] - g["day"].shift(1)).dt.days <= max_gap) & ((g["day"].shift(-1) - df["day"]).dt.days <= max_gap)
    up = (df["mid"] > factor * before) & (df["mid"] > factor * after)
    down = (df["mid"] * factor < before) & (df["mid"] * factor < after)
    return near & (up | down)


def far_from_local(df: pd.DataFrame, factor: float = 3.0, days: str = "31D") -> pd.Series:
    """True where a price is more than `factor` away from the product's median of the surrounding month."""
    local = (
        df.set_index("day").groupby("product_id")["mid"]
        .rolling(days, center=True, min_periods=5).median().reset_index(drop=True)
    )
    ratio = df["mid"].to_numpy() / local.to_numpy()
    return pd.Series((ratio > factor) | (ratio < 1 / factor), index=df.index)


def bad_bulletins(df: pd.DataFrame, share: float = 0.2) -> set[pd.Timestamp]:
    """Days on which many products change for one bulletin and return to exactly the old price in the next.

    On a normal day a few percent do. Above 20% the bulletin itself is wrong: in this data every such day
    is a public holiday, when the market is closed.
    """
    g = df.groupby("product_id")["mid"]
    before, after = g.shift(1), g.shift(-1)
    returned = (df["mid"] != before) & (before == after)
    by_day = returned.groupby(df["day"]).mean()
    return set(by_day[by_day > share].index)


def exclusion_reason(df: pd.DataFrame) -> pd.DataFrame:
    """Label rows that are errors rather than prices. Rows are labelled, never deleted."""
    df = df.sort_values(["product_id", "day"]).reset_index(drop=True)
    spike = reverted_spike(df)
    df["reason"] = ""
    df.loc[far_from_local(df), "reason"] = "far from local median"
    df.loc[spike, "reason"] = "one-bulletin spike"
    df.loc[df["day"].isin(bad_bulletins(df)), "reason"] = "bad bulletin"
    return df


def main() -> dict[str, int]:
    recodes = pd.read_csv(RECODES).set_index("old_id")["new_id"].to_dict()
    df, log = clean(load_raw(), recodes)
    df = exclusion_reason(df)
    for reason, n in df.loc[df["reason"] != "", "reason"].value_counts().items():
        log["excluded: " + reason] = int(n)
    cat = pd.read_csv(CATALOGUE)
    DB.unlink(missing_ok=True)
    con = duckdb.connect(str(DB))
    con.register("df", df)
    con.register("cat", cat)
    for name in ("01_tables.sql", "02_weekly.sql", "03_market_index.sql", "04_season.sql"):
        con.execute((ROOT / "sql" / name).read_text(encoding="utf-8"))
    log["products"] = con.execute("select count(*) from dim_product").fetchone()[0]
    log["days"] = con.execute("select count(distinct day) from fact_price").fetchone()[0]
    con.execute("create or replace table build_log as select * from (values " +
                ",".join(f"('{k}', {v})" for k, v in log.items()) + ") t(step, n)")
    con.close()
    return log


if __name__ == "__main__":
    for step, n in main().items():
        print(f"{step:24s}{n:>10,}")
