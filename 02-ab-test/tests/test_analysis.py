"""The estimates: against a textbook formula, against a planted effect, and against pure chance."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from test_model import model, random_games

import analyse
from analyse import codes, decide, false_alarms, ratio, slope

ROOT = Path(__file__).resolve().parents[1]


def made_up(seed: int, on_win: float, on_again: float, players: int = 400, games: int = 20):
    """Players with their own habits; colour adds on_win to winning and on_again to playing again."""
    rng = np.random.default_rng(seed)
    player = np.repeat(np.arange(players), games)
    habit = np.repeat(rng.uniform(-0.3, 0.2, players), games)
    stratum = rng.integers(0, 6, len(player))
    white = rng.random(len(player)) < 0.3 + 0.08 * stratum          # the draw differs between strata, as on the server
    win = rng.random(len(player)) < 0.40 + 0.02 * stratum + on_win * white
    again = rng.random(len(player)) < 0.70 + habit + 0.01 * stratum + on_again * white
    return again, win, white, stratum, player


def test_slope_equals_the_textbook_regression():
    again, _, white, stratum, player = made_up(1, 0.05, 0.0, players=60)
    game = np.random.default_rng(2).permutation(np.repeat(np.arange(len(player) // 2), 2))
    x = np.column_stack([white, np.eye(6)[stratum]]).astype(float)
    y, bread = again.astype(float), np.linalg.inv(x.T @ x)
    beta = bread @ x.T @ y
    u = x * (y - x @ beta)[:, None]

    def meat(c, small=True):
        s = pd.DataFrame(u).groupby(c).sum().to_numpy()
        return s.T @ s * (len(s) / (len(s) - 1) if small else 1)

    one = (bread @ meat(player) @ bread)[0, 0] ** 0.5
    two = (bread @ (meat(player) + meat(game) - meat(np.arange(len(y)), small=False)) @ bread)[0, 0] ** 0.5
    got = slope(again, white, stratum, player)
    assert np.isclose(got["value"], 100 * beta[0]) and np.isclose(got["se"], 100 * one)
    assert np.isclose(slope(again, white, stratum, player, game)["se"], 100 * two)


def test_a_planted_effect_is_found_and_its_interval_is_honest():
    runs = [made_up(s, on_win=0.10, on_again=0.03) for s in range(200)]
    again = [slope(a, x, s, p) for a, _, x, s, p in runs]
    easier = [ratio(a, w, x, s, p) for a, w, x, s, p in runs]
    for found, truth in ((again, 3.0), (easier, 3.0)):               # 0.03 / 0.10 x 10 points = 3 points
        assert abs(np.median([f["value"] for f in found]) - truth) < 0.3
        assert 0.90 <= np.mean([f["low"] <= truth <= f["high"] for f in found]) <= 0.99


def test_counting_games_raises_false_alarms_and_counting_players_does_not():
    again, _, _, _, player = made_up(5, 0, 0, players=1500, games=30)
    got = false_alarms(again, player, splits=600)
    assert got["by_game"] > 15 and 3 <= got["by_player"] <= 7.5


@pytest.mark.parametrize("low, high, answer", [(-0.4, 0.99, "do not spend effort"), (1.01, 3, "worth a product test"), (0.5, 1.5, "not settled")])
def test_the_decision_rule_of_the_plan(low, high, answer):
    assert decide({"low": low, "high": high}) == answer


def test_codes_separate_every_combination():
    assert codes(np.array(["a", "a", "b", "b"]), np.array([1, 2, 1, 1])).tolist() == [0, 1, 2, 2]


def test_the_analysis_refuses_an_unfair_draw():
    con = model(random_games(uneven=True))
    with pytest.raises(SystemExit, match="not fair"):
        analyse.analyse(con, "test", splits=1)


def test_next_day_by_hand():
    from test_model import game
    day = 24 * 60
    con = model([game(0, 1, 2), game(5, 1, 3), game(day, 1, 4), game(3 * day, 98, 99)])
    rows = con.execute("select player_id, color, next_day from mart_day order by day, player_id").fetchall()
    # the first day: 1 comes back, 2 and 3 do not; second day: nobody comes back, and the third day is complete but empty
    assert rows == [(1, "white", True), (2, "black", False), (3, "black", False), (1, "white", False), (4, "black", False)]
