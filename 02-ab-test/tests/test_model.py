"""The SQL model, on a handful of made-up games."""
import duckdb
import numpy as np
import pandas as pd
import pytest

from build import run_sql

NOON = 1572609600      # 1 November 2019, 12:00 UTC


def model(rows: list[dict] | pd.DataFrame) -> duckdb.DuckDBPyConnection:
    default = {"month": "test", "white_half_points": 2, "white_elo": 1500, "black_elo": 1500, "base": 180, "increment": 0,
               "plies": 40, "time_forfeit": False, "tournament": False, "bot": False}
    df = rows if isinstance(rows, pd.DataFrame) else pd.DataFrame([default | {"game_id": i} | r for i, r in enumerate(rows, 1)])
    con = duckdb.connect()
    con.register("raw_game", df)
    run_sql(con)
    return con


def game(minute: float, white: int, black: int, **more) -> dict:
    return {"started": NOON + int(60 * minute), "white_id": white, "black_id": black} | more


LATER = game(600, 98, 99)                            # keeps the other games away from the end of the data


def test_playing_again_and_sessions_by_hand():
    # Player 1 starts at 0, 10, 70, 131, 300 and 330 minutes: gaps of 10, 60, 61, 169 and 30.
    starts = [0, 10, 70, 131, 300, 330]
    con = model([game(m, 1, 10 + i) for i, m in enumerate(starts)] + [LATER])
    rows = con.execute("select again_60, session_no from play where player_id = 1 order by started_at").fetchall()
    assert [r[0] for r in rows] == [True, True, False, False, True, False]
    assert [r[1] for r in rows] == [1, 1, 1, 2, 3, 3]


def test_order_comes_from_the_clock_not_from_the_file():
    con = model([game(20, 1, 3, white_half_points=0), game(0, 2, 1, white_half_points=0), LATER])
    assert con.execute("select prev_color, prev_score from play where player_id = 1 order by started_at").fetchall() == [
        (None, None), ("black", 1.0)]


def test_every_reason_for_leaving_a_row_out():
    con = model([game(0, 1, 2, tournament=True), game(5, 3, 4, bot=True), game(10, 5, 6, base=600), game(15, 7, 8, white_half_points=-1),
                 game(20, 9, 10, black_elo=-1), game(25, 11, 12), game(30, 12, 11), game(599, 13, 14), LATER])
    got = dict(con.execute("select game_id, min(reason) from excluded_play group by game_id having count(*) = 2").fetchall())
    assert got == {1: "tournament", 2: "bot", 3: "other time control", 4: "no result", 5: "no rating",
                   7: "same opponent as before", 8: "last 60 minutes", 9: "last 60 minutes"}
    assert con.execute("select distinct game_id from mart_play").fetchall() == [(6,)]


def random_games(n: int = 3000, players: int = 60, seed: int = 1, uneven: bool = False) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    white = rng.integers(1, players + 1, n)
    black = (white + rng.integers(1, players, n) - 1) % players + 1
    if uneven:                                       # low numbers always get White
        white, black = np.minimum(white, black), np.maximum(white, black)
    strength = 1000 + 10 * np.arange(players + 1)
    return pd.DataFrame({
        "month": "test", "game_id": np.arange(1, n + 1), "started": NOON + np.sort(rng.integers(0, 3 * 86400, n)), "white_id": white,
        "black_id": black, "white_half_points": rng.integers(0, 3, n), "white_elo": strength[white], "black_elo": strength[black],
        "base": rng.choice([60, 180, 300], n), "increment": 0, "plies": 40, "time_forfeit": False, "tournament": False, "bot": False})


def test_the_past_does_not_change_when_the_future_does():
    df, cut = random_games(), NOON + 86400
    changed = df.copy()
    late = changed["started"] > cut
    changed.loc[late, "white_half_points"] = 0
    changed.loc[late, ["white_id", "black_id"]] = changed.loc[late, ["black_id", "white_id"]].to_numpy()
    changed.loc[late, "white_elo"] += 300
    ask = f"""select game_id, player_id, color, prev_color, stratum, time_control, elo, opponent_elo, prev_score, session_no
              from mart_play where started_at <= epoch_ms({cut}::bigint * 1000) order by game_id, player_id"""
    before, after = model(df).execute(ask).fetchall(), model(changed).execute(ask).fetchall()
    assert len(before) > 1000 and before == after


def test_coin_numbers_equal_a_regression_with_one_intercept_per_stratum():
    con = model(random_games())
    d = con.execute("select color, stratum, elo, prev_score from mart_play").df()
    d["white"] = (d["color"] == "white").astype(float)
    got = dict(con.execute("select measure, value from mart_coin").fetchall())
    prev_win = (d["prev_score"] == 1).where(d["prev_score"].notna())
    for name, y, scale in (("rating gap", d["elo"], 1), ("previous win gap", prev_win, 100)):
        part = d.assign(y=y.astype(float))[y.notna()]
        x = np.column_stack([part["white"], pd.get_dummies(part["stratum"]).astype(float)])
        assert np.isclose(np.linalg.lstsq(x, part["y"], rcond=None)[0][0] * scale, got[name])


@pytest.mark.parametrize("measure", ["rating gap", "one-sided regulars"])
def test_the_coin_check_catches_an_uneven_draw(measure):
    con = model(random_games(uneven=True))
    assert con.execute("select passes from mart_coin where measure = ?", [measure]).fetchone() == (False,)
