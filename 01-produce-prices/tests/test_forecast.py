import numpy as np
import pandas as pd
import pytest

import forecast as fc


@pytest.fixture(scope="module")
def panel():
    weeks = pd.date_range("2015-01-05", periods=300, freq="7D")
    rng = np.random.default_rng(0)
    season = np.sin(2 * np.pi * np.arange(300) / 52)[:, None]
    lp = pd.DataFrame(season + rng.normal(0, 0.05, (300, 6)).cumsum(axis=0) * 0.3 + 2, index=weeks, columns=range(6))
    lp.columns.name = "product_id"
    return lp, lp * 0 + 0.5


@pytest.mark.parametrize("h", [1, 4, 8])
def test_features_do_not_see_the_future(panel, h):
    """Change every price after week 250: no feature up to week 250 may move."""
    lp, sp = panel
    cut = lp.index[250]
    later = lp.copy()
    later.loc[later.index > cut] += 3.0
    a, b = (f.loc[f["week"] <= cut, fc.FEATURES].reset_index(drop=True) for f in (fc.features(x, sp, h) for x in (lp, later)))
    pd.testing.assert_frame_equal(a, b)


def test_seasonal_change_finds_the_season(panel):
    lp, _ = panel
    guess = fc.seasonal_change(lp, 4).stack()
    real = (lp.shift(-4) - lp).stack()
    both = pd.concat([guess, real], axis=1).dropna()
    assert both.corr().iloc[0, 1] > 0.8


def test_buying_rule_is_never_better_than_perfect_foresight(panel):
    lp, _ = panel
    lp = lp.set_axis(pd.date_range("2019-01-07", periods=300, freq="7D"))
    bt = pd.concat([(lp.shift(-h) - lp).stack().rename("model").reset_index().set_axis(["week", "product_id", "model"], axis=1)
                    .assign(h=h) for h in (1, 2, 3)])
    out = fc.buying_rule(lp, bt, storable=list(range(6)))
    assert np.allclose(out["saving_rule"], out["saving_perfect"])          # perfect forecasts reach the ceiling
    noisy = bt.assign(model=np.random.default_rng(1).normal(0, 0.2, len(bt)))
    assert (fc.buying_rule(lp, noisy, list(range(6)))["saving_rule"] <= out["saving_perfect"] + 1e-9).all()
