"""The experiment, exactly as fixed in PLAN.md: effect of the colour on winning and on playing again, checks, decision.

    python src/analyse.py              # reads data/ab.duckdb, writes reports/results.json
    python src/analyse.py 2019-10      # rehearsal on the exploration month: prints, writes nothing
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import duckdb
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "ab.duckdb"
OUT = ROOT / "reports" / "results.json"
MONTH = "2019-11"
Z = 1.959964
EASIER = 10.0          # an "easier match" = this many points more chance of winning
WORTH_IT = 1.0         # points of playing again that would pay for the work: an assumption, see PLAN.md
SPLITS = 1000


def codes(*columns: np.ndarray) -> np.ndarray:
    """One integer 0..k-1 per distinct combination of the columns."""
    out = np.zeros(len(columns[0]), dtype=np.int64)
    for col in columns:
        _, part = np.unique(col, return_inverse=True)
        _, out = np.unique(out * (part.max() + 1) + part, return_inverse=True)
    return out


def within(v: np.ndarray, stratum: np.ndarray) -> np.ndarray:
    """Values minus the mean of their stratum: the same as one intercept per stratum."""
    n = np.bincount(stratum)
    return v - (np.bincount(stratum, v) / np.maximum(n, 1))[stratum]


def variance(score: np.ndarray, *clusters: np.ndarray) -> float:
    """Sum of squared cluster totals. Two crossed clusters: A + B - (A and B), here a single row."""
    def one(c: np.ndarray) -> float:
        totals = np.bincount(c, score)
        groups = np.count_nonzero(np.bincount(c))
        return float((totals ** 2).sum()) * groups / (groups - 1)

    if len(clusters) == 1:
        return one(clusters[0])
    return sum(one(c) for c in clusters) - float((score ** 2).sum())


def slope(y: np.ndarray, x: np.ndarray, stratum: np.ndarray, *clusters: np.ndarray, scale: float = 100) -> dict:
    """Least squares of y on x with one intercept per stratum; standard error clustered. In percentage points."""
    x, y = within(x.astype(float), stratum), within(y.astype(float), stratum)
    sxx = float(x @ x)
    b = float(x @ y) / sxx
    se = variance(x * (y - b * x), *clusters) ** 0.5 / sxx
    return interval(b * scale, se * scale)


def ratio(again: np.ndarray, win: np.ndarray, x: np.ndarray, stratum: np.ndarray, *clusters: np.ndarray) -> dict:
    """Change in playing again when the chance of winning rises by EASIER points (effect on again / effect on winning)."""
    x, again, win = within(x.astype(float), stratum), within(again.astype(float), stratum), within(win.astype(float), stratum)
    sxw = float(x @ win)
    r = float(x @ again) / sxw
    se = variance(x * (again - r * win), *clusters) ** 0.5 / abs(sxw)
    return interval(r * EASIER, se * EASIER)


def interval(value: float, se: float) -> dict:
    return {"value": value, "se": se, "low": value - Z * se, "high": value + Z * se}


def decide(easier: dict, worth_it: float = WORTH_IT) -> str:
    if easier["high"] < worth_it:
        return "do not spend effort"
    return "worth a product test" if easier["low"] > worth_it else "not settled"


def dashboard_prediction(score: np.ndarray, again: np.ndarray, white: np.ndarray, stratum: np.ndarray) -> float:
    """Effect of White on playing again if the plain rates after a win, a draw and a loss were causes."""
    x = within(white.astype(float), stratum)
    return 100 * sum(float(x @ (score == s)) / float(x @ x) * float(again[score == s].mean()) for s in (1.0, 0.5, 0.0))


def false_alarms(again: np.ndarray, player: np.ndarray, splits: int = SPLITS, seed: int = 11) -> dict:
    """A/A test: split the players at random, compare the two halves, count how often p < 0.05."""
    _, p = np.unique(player, return_inverse=True)
    n, s = np.bincount(p).astype(float), np.bincount(p, again.astype(float))
    rng = np.random.default_rng(seed)
    hits = np.zeros(2)
    for _ in range(splits):
        a = rng.random(len(n)) < 0.5
        diff, by_game, by_player = 0.0, 0.0, 0.0
        for group, sign in ((a, 1), (~a, -1)):
            total, r = n[group].sum(), s[group].sum() / n[group].sum()
            diff += sign * r
            by_game += r * (1 - r) / total
            by_player += ((s[group] - r * n[group]) ** 2).sum() / total ** 2
        hits += [abs(diff) > Z * by_game ** 0.5, abs(diff) > Z * by_player ** 0.5]
    return {"splits": splits, "by_game": 100 * hits[0] / splits, "by_player": 100 * hits[1] / splits}


def hidden_share(again: np.ndarray, win: np.ndarray, white: np.ndarray, effect: dict, easier: dict) -> float:
    """Share of the Black draws, beyond White's, that would have to end unseen with no new game in the hour, before the rule stops saying no.

    With a share h of unseen leavers the rates of Black fall by the factor (1 - h). The width of the interval is kept.
    """
    black_again, black_win = 100 * again[~white].mean(), 100 * win[~white].mean()
    first_step, half = effect["win"]["value"], easier["high"] - easier["value"]
    need = (WORTH_IT - half) / EASIER                       # points of playing again per point of winning
    return 100 * (need * first_step - effect["again"]["value"]) / (black_again - need * black_win)


def load(con: duckdb.DuckDBPyConnection, month: str) -> dict[str, np.ndarray]:
    return con.execute("""
        select m.game_id, m.player_id, m.color = 'white' as white, m.score, m.again_60 as again, m.stratum, m.prev_color, m.time_control,
               coalesce(m.prev_score, -1) as prev_score, m.elo, m.opponent_elo, coalesce(o.prev_color, 'none') as opponent_prev
        from mart_play m
        join play o on o.month = m.month and o.game_id = m.game_id and o.player_id = m.opponent_id
        where m.month = ? order by m.game_id, m.player_id""", [month]).fetchnumpy()


def analyse(con: duckdb.DuckDBPyConnection, month: str, splits: int = SPLITS) -> dict:
    failed = con.execute("select measure from mart_coin where month = ? and not passes", [month]).fetchall()
    if failed:
        raise SystemExit(f"{month}: the draw was not fair ({', '.join(m for m, in failed)}). The plan says: stop here.")
    d = load(con, month)
    text = {k: codes(np.asarray(d[k]).astype(str)) for k in ("stratum", "prev_color", "time_control", "opponent_prev")}
    white, again, score = np.asarray(d["white"], bool), np.asarray(d["again"], bool), np.asarray(d["score"], float)
    win, stratum, player, game = score == 1, text["stratum"], codes(d["player_id"]), codes(d["game_id"])
    elo_band = np.asarray(d["elo"]) // 100

    effect = {"win": slope(win, white, stratum, player), "again": slope(again, white, stratum, player)}
    easier = ratio(again, win, white, stratum, player)
    predicted = dashboard_prediction(score, again, white, stratum)

    backups = {}
    for name, strata, clusters in (("clustered by player and game", stratum, (player, game)),
                                   ("opponent's previous colour added", codes(stratum, text["opponent_prev"]), (player,)),
                                   ("own rating added", codes(stratum, elo_band), (player,))):
        backups[name] = {"win": slope(win, white, strata, *clusters), "again": slope(again, white, strata, *clusters),
                         "easier": ratio(again, win, white, strata, *clusters)}

    slices = {}
    for column in ("time_control", "prev_color"):
        for value in np.unique(np.asarray(d[column]).astype(str)):
            m = np.asarray(d[column]).astype(str) == value
            slices[f"{column}: {value}"] = {"plays": int(m.sum()), **{
                k: slope(y[m], white[m], stratum[m], player[m]) for k, y in (("win", win), ("again", again))}}

    day = con.execute("select player_id, color = 'white' as white, stratum, next_day from mart_day where month = ?", [month]).fetchnumpy()
    next_day = {"player_days": len(day["white"]), "rate": 100 * float(np.mean(day["next_day"])), **slope(
        np.asarray(day["next_day"]), np.asarray(day["white"]), codes(np.asarray(day["stratum"]).astype(str)), codes(day["player_id"]))}

    # Opponents are not drawn at random: observational, adjusted for time control, own rating, previous colour and result.
    advantage = (np.asarray(d["opponent_elo"], float) - np.asarray(d["elo"], float)) / 100
    adjust = codes(stratum, elo_band, d["prev_score"])
    opponent = {"win": slope(win, advantage, adjust, player), "again": slope(again, advantage, adjust, player),
                "easier": ratio(again, win, advantage, adjust, player)}

    return {
        "month": month, "plays": len(white), "players": int(player.max() + 1),
        "dashboard": {"after_win": 100 * float(again[win].mean()), "after_draw": 100 * float(again[score == 0.5].mean()),
                      "after_loss": 100 * float(again[score == 0].mean())},
        "rates": {f"{name}_{c}": 100 * float(y[m].mean()) for name, y in (("win", win), ("again", again))
                  for c, m in (("white", white), ("black", ~white))},
        "effect": effect, "predicted_by_dashboard": predicted,
        "prediction_excluded": not effect["again"]["low"] <= predicted <= effect["again"]["high"],
        "easier_match": easier, "decision": decide(easier), "backups": backups, "slices": slices, "next_day": next_day,
        "opponent_100_stronger": opponent, "false_alarms": false_alarms(again, player, splits),
        "hidden_black_leavers": hidden_share(again, win, white, effect, easier),
    }


def rounded(v):
    if isinstance(v, dict):
        return {k: rounded(x) for k, x in v.items()}
    return round(v, 6) if isinstance(v, float) else v


def main(month: str = MONTH) -> None:
    with duckdb.connect(str(DB), read_only=True) as con:
        text = json.dumps(rounded(analyse(con, month)), indent=2)
    if month == MONTH:
        OUT.parent.mkdir(exist_ok=True)
        OUT.write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main(*sys.argv[1:2])
