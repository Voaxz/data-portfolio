import pandas as pd

from build import bad_bulletins, clean, exclusion_reason


def frame(prices, start: str = "2024-01-01") -> pd.DataFrame:
    days = pd.bdate_range(start, periods=len(next(iter(prices.values()))))
    return pd.concat(
        pd.DataFrame({"day": days, "product_id": pid, "name": "x", "kind": "SEBZE", "unit": "KG",
                      "low": [0.8 * p for p in ps], "mid": ps, "high": [1.2 * p for p in ps]})
        for pid, ps in prices.items())


CALM = {pid: [5.0] * 8 for pid in range(100, 110)}          # ten products that never move


def test_swapped_low_and_high_are_put_right():
    df = frame({1: [10.0, 10.0, 10.0]})
    df.loc[df.index[1], ["low", "high"]] = [12.0, 8.0]
    out, log = clean(df)
    assert (out["low"] <= out["high"]).all() and log["low_high_swapped"] == 1


def test_renamed_product_becomes_one_series():
    old, new = frame({158: [20.0] * 3}), frame({1596: [22.0] * 3}, start="2024-01-04")
    out, _ = clean(pd.concat([old, new]), {158: 1596})
    assert out["product_id"].unique().tolist() == [1596] and out["day"].is_unique


def test_one_day_typing_error_is_labelled_and_kept_on_file():
    out = exclusion_reason(clean(frame({1: [10, 10, 10, 100, 10, 10, 10, 10]} | CALM))[0])
    assert out.loc[out["reason"] != "", "mid"].tolist() == [100]


def test_real_price_rise_is_not_an_error():
    out = exclusion_reason(clean(frame({1: [10, 10, 10, 25, 26, 25, 27, 26]} | CALM))[0])
    assert (out["reason"] == "").all()


def test_bulletin_that_jumps_and_returns_is_dropped_as_a_whole():
    prices = {i: [10.0, 10.0, 16.0, 10.0, 10.0] for i in range(1, 4)} | {9: [7.0] * 5}
    df, _ = clean(frame(prices))
    df = df.sort_values(["product_id", "day"]).reset_index(drop=True)
    assert len(bad_bulletins(df)) == 1
    assert (exclusion_reason(df).groupby("reason").size()["bad bulletin"]) == 4
