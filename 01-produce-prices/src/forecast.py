"""Walk-forward price forecasts, 1 to 8 weeks ahead, with intervals and a buying rule.

Every number for year Y is produced by models that saw only data up to 31 December of Y-1,
so the error reported here is the error a buyer would really have had.

    python src/forecast.py          # backtest + forecast from the latest week
"""
from __future__ import annotations

from pathlib import Path

import duckdb
import lightgbm as lgb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "prices.duckdb"
HORIZONS = (1, 2, 3, 4, 8)
FIRST_TEST_YEAR = 2019
MIN_WEEKS = 150                  # products with a shorter history are shown but not modelled
WIDTH = 0.80                     # nominal width of the prediction interval
FEATURES = ["season", "momentum4", "momentum1", "vs_market", "market4", "spread", "still", "iso_week"]
PARAMS = dict(objective="l1", learning_rate=0.05, num_leaves=15, min_child_samples=200, subsample=0.8,
              subsample_freq=1, colsample_bytree=0.8, n_estimators=250, reg_lambda=5.0, verbose=-1,
              random_state=7, num_threads=2)


def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Log weekly prices and log(high/low) as week x product tables on a gap-free weekly index."""
    with duckdb.connect(str(DB), read_only=True) as con:
        w = con.execute("select week, product_id, price, low, high from mart_weekly").df()
    w["week"] = pd.to_datetime(w["week"])
    keep = w.groupby("product_id")["week"].transform("size") >= MIN_WEEKS
    w = w[keep].assign(lp=lambda d: np.log(d["price"]), sp=lambda d: np.log(d["high"] / d["low"]))
    weeks = pd.date_range(w["week"].min(), w["week"].max(), freq="7D")
    return (w.pivot(index="week", columns="product_id", values=v).reindex(weeks) for v in ("lp", "sp"))


def seasonal_change(lp: pd.DataFrame, h: int) -> pd.DataFrame:
    """What the price usually did over the next h weeks at this time of year.

    Median over all EARLIER years of the change from week w to w+h, pooled over w-1, w, w+1.
    A past year counts only once its week w+h has been observed.
    """
    change = lp.shift(-h) - lp                         # change that started in week t, known at t+h
    out = np.full(lp.shape, np.nan)
    vals = change.to_numpy()
    n = len(lp)
    for t in range(n):
        past = [t - 52 * k + j for k in range(1, 12) for j in (-1, 0, 1)]
        past = [p for p in past if 0 <= p and p + h <= t]
        if len(past) >= 4:
            block = vals[past]
            enough = np.isfinite(block).sum(axis=0) >= 4
            if enough.any():
                out[t, enough] = np.nanmedian(block[:, enough], axis=0)
    return pd.DataFrame(out, index=lp.index, columns=lp.columns)


def features(lp: pd.DataFrame, sp: pd.DataFrame, h: int) -> pd.DataFrame:
    """Long table: one row per product and origin week. Uses information up to the origin week only."""
    yoy = lp - lp.shift(52)
    market_yoy = yoy.median(axis=1)
    level = (lp - lp.shift(1)).median(axis=1).fillna(0).cumsum()
    unchanged = lp.diff().abs() < 1e-9
    still = unchanged.astype(int).apply(lambda s: s.groupby((s == 0).cumsum().to_numpy()).cumsum())
    parts = {
        "season": seasonal_change(lp, h),
        "momentum1": lp - lp.shift(1),
        "momentum4": lp - lp.shift(4),
        "vs_market": yoy.sub(market_yoy, axis=0),
        "spread": sp,
        "still": still,
        "now": lp,
        "target": lp.shift(-h) - lp,
    }
    long = pd.concat({k: v.stack(future_stack=True) for k, v in parts.items()}, axis=1)
    long.index.names = ["week", "product_id"]
    long = long.reset_index()
    long["market4"] = long["week"].map(level - level.shift(4))
    long["iso_week"] = long["week"].dt.isocalendar().week.astype(int)
    return long[long["now"].notna()]


def backtest(lp: pd.DataFrame, sp: pd.DataFrame, h: int) -> tuple[pd.DataFrame, lgb.LGBMRegressor, pd.DataFrame]:
    """Yearly walk-forward. Returns out-of-sample predictions, the final model and the feature table."""
    data = features(lp, sp, h)
    usable = data["season"].notna()
    out = []
    last_year = data["week"].dt.year.max()
    for year in range(FIRST_TEST_YEAR, last_year + 1):
        cut = pd.Timestamp(year, 1, 1)
        known = data["week"] + pd.Timedelta(weeks=h) < cut            # target already observed at the cut
        train = data[usable & known & data["target"].notna()]
        test = data[usable & (data["week"].dt.year == year) & data["target"].notna()].copy()
        if len(train) < 1000 or test.empty:
            continue
        model = lgb.LGBMRegressor(**PARAMS).fit(train[FEATURES], train["target"])
        test["model"] = model.predict(test[FEATURES])
        out.append(test)
    done = data[usable & data["target"].notna()]
    final = lgb.LGBMRegressor(**PARAMS).fit(done[FEATURES], done["target"])
    return pd.concat(out).assign(h=h), final, data


def volatility_class(lp: pd.DataFrame, before: pd.Timestamp | None = None) -> pd.Series:
    """0 calm, 1 medium, 2 jumpy: terciles of the mean absolute 4-week log change, using data before a date."""
    part = lp if before is None else lp[lp.index < before]
    v = (part.shift(-4) - part).abs().mean().dropna()
    return pd.qcut(v, 3, labels=False).rename("vol")


def add_intervals(bt: pd.DataFrame, lp: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Interval for year Y from the out-of-sample errors of the years before Y (same horizon, same class)."""
    bt = bt.assign(err=bt["target"] - bt["model"], year=bt["week"].dt.year)
    quantiles = [(1 - WIDTH) / 2, 1 - (1 - WIDTH) / 2]

    def bands(rows: pd.DataFrame, vol: pd.Series) -> pd.DataFrame:
        q = rows.merge(vol, left_on="product_id", right_index=True).groupby(["h", "vol"])["err"].quantile(quantiles).unstack()
        q.columns = ["q_lo", "q_hi"]
        return q.reset_index()

    parts = []
    for year in sorted(bt["year"].unique())[1:]:
        cut = pd.Timestamp(year, 1, 1)
        vol = volatility_class(lp, cut)
        seen = bt[bt["week"] + pd.to_timedelta(7 * bt["h"], unit="D") < cut]
        now = bt[bt["year"] == year].merge(vol, left_on="product_id", right_index=True)
        parts.append(now.merge(bands(seen, vol), on=["h", "vol"], how="left"))
    test = pd.concat(parts)
    test["inside"] = test["err"].between(test["q_lo"], test["q_hi"])
    return test, bands(bt, volatility_class(lp))


def score(bt: pd.DataFrame) -> pd.DataFrame:
    """Mean absolute error in percent of price, against 'price stays' and 'usual seasonal change'."""
    rows = []
    for h, g in bt.groupby("h"):
        big = g["target"].abs() > np.log(1.10)
        rows.append({
            "weeks_ahead": h, "forecasts": len(g),
            "no_change": (np.exp(g["target"].abs()) - 1).mean(),
            "season_only": (np.exp((g["target"] - g["season"]).abs()) - 1).mean(),
            "model": (np.exp((g["target"] - g["model"]).abs()) - 1).mean(),
            "direction_when_moved_10pct": (np.sign(g.loc[big, "model"]) == np.sign(g.loc[big, "target"])).mean(),
        })
    s = pd.DataFrame(rows)
    s["gain_vs_no_change"] = 1 - s["model"] / s["no_change"]
    return s


def buying_rule(lp: pd.DataFrame, bt: pd.DataFrame, storable: list[int], hold: float = 0.01) -> pd.DataFrame:
    """Buy one week or four weeks at a time? Simulated on real prices, one unit needed per week.

    hold = cost of keeping goods one week (money tied up, spoilage) as a share of the price paid.
    """
    pred = bt.pivot_table(index=["product_id", "week"], columns="h", values="model")
    rows = []
    for pid in [p for p in storable if p in lp.columns]:
        price = np.exp(lp[pid]).loc[f"{FIRST_TEST_YEAR}-01-01":]
        w = price.index
        plans = {"weekly": 0.0, "always_4": 0.0, "rule": 0.0, "perfect": 0.0}
        t, used, ahead = 0, 0, 0
        while t + 4 <= len(price):
            p = price.iloc[t:t + 4].to_numpy()
            if not np.isfinite(p).all() or (pid, w[t]) not in pred.index:
                t += 1
                continue
            stock = 4 * p[0] + hold * p[0] * (1 + 2 + 3)
            weekly = p.sum()
            f = pred.loc[(pid, w[t])]
            expected = p[0] * (1 + np.exp(f[1]) + np.exp(f[2]) + np.exp(f[3]))
            buy_ahead = expected > stock
            plans["weekly"] += weekly / p[0]
            plans["always_4"] += stock / p[0]
            plans["rule"] += (stock if buy_ahead else weekly) / p[0]
            plans["perfect"] += min(stock, weekly) / p[0]
            ahead += buy_ahead
            used += 1
            t += 4
        if used:
            rows.append({"product_id": pid, "decisions": used, "bought_ahead": ahead,
                         **{f"saving_{k}": 1 - plans[k] / plans["weekly"] for k in ("always_4", "rule", "perfect")}})
    return pd.DataFrame(rows)


def main() -> None:
    lp, sp = load()
    bts, finals = [], {}
    for h in HORIZONS:
        bt, model, data = backtest(lp, sp, h)
        bts.append(bt)
        finals[h] = (model, data)
    bt = pd.concat(bts, ignore_index=True)
    tested, bands = add_intervals(bt, lp)
    scores = score(bt)
    cover = tested.groupby("h")["inside"].mean().rename("interval_coverage").reset_index()
    scores = scores.merge(cover, left_on="weeks_ahead", right_on="h").drop(columns="h")

    last = lp.index.max()
    vol = volatility_class(lp)
    rows = []
    for h, (model, data) in finals.items():
        now = data[(data["week"] == last) & data["season"].notna()].copy()
        now["change"] = model.predict(now[FEATURES])
        now = now.merge(vol, left_on="product_id", right_index=True).merge(bands[bands["h"] == h], on="vol")
        for k, q in (("price", 0.0), ("lo", "q_lo"), ("hi", "q_hi")):
            now[k] = np.exp(now["now"] + now["change"] + (now[q] if q else 0.0))
        rows.append(now.assign(weeks_ahead=h, origin=last)[["origin", "product_id", "weeks_ahead", "price", "lo", "hi"]])
    forecast = pd.concat(rows)

    with duckdb.connect(str(DB)) as con:
        storable = [r[0] for r in con.execute("select product_id from dim_product where storable").fetchall()]
        rule = buying_rule(lp, bt, storable)
        yearly = pd.concat([score(g).assign(year=y) for y, g in bt.groupby(bt["week"].dt.year)])
        for name, table in {"model_scores": scores, "model_scores_by_year": yearly, "forecast": forecast,
                            "buying_rule": rule}.items():
            con.register("t", table)
            con.execute(f"create or replace table {name} as select * from t")
        con.execute((ROOT / "sql" / "05_answers.sql").read_text(encoding="utf-8"))
    pd.options.display.float_format = "{:.3f}".format
    print(scores.to_string(index=False))
    print(rule.to_string(index=False))


if __name__ == "__main__":
    main()
