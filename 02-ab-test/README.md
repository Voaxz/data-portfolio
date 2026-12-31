# Do easier matches keep players?

Players leave after losing, so product teams are tempted to make matches easier. This project tests that idea with
<!--n:games-->4,238,243 real online chess games, in which the server hands out a small advantage by a draw.

![Left: White wins 49.8% of games and Black 46.4%, but both play again 79.3% of the time. Right: extra returns per 1,000 easier matches, about 1 in the experiment, against 5 implied by the dashboard and 10 needed](reports/effect.png)

## What I found

**Making a match 10 points easier to win brings back about <!--n:easier-->1 extra player per 1,000 matches, and very likely no
more than <!--n:easier_high-->3.** So: do not spend effort on easier matches to keep players. The plan asked for
10 before the work would pay. That 10 is an assumption, but any limit above about 3 gives the same answer.

| Measured on <!--n:plays-->5,304,128 player-games | Result | 95% interval |
| --- | ---: | ---: |
| Dashboard view: plays again within an hour after a win, after a loss | <!--n:after_win-->81.8%, <!--n:after_loss-->76.7% | |
| Effect of White on winning | <!--n:win-->+3.45 points | <!--n:win_low-->+3.36 to <!--n:win_high-->+3.55 |
| Effect of White on playing again | <!--n:again-->+0.04 points | <!--n:again_low-->-0.03 to <!--n:again_high-->+0.10 |
| The same effect, if the dashboard gap were cause and effect | <!--n:predicted-->+0.18 points | outside the interval |

The dashboard gap of five points is real, but the best estimate is that losing itself explains about a fifth of it, and at most
three fifths. The rest comes from who loses and when: a tired player, for example, may both lose more and leave more.

## The idea

Comparing players after a win with players after a loss is not an experiment: a tired player both loses more and leaves
more. A fair answer needs something that changes the chance of winning at random. In quick games on Lichess in 2019 the
server chose who played White, and White wins slightly more often. Every game is therefore a small A/B test.

The usual A/B portfolio project runs one test on two ready-made groups. Here the plan was published before the test data was
opened, the code was finished before the result was read, and the draw had to pass a fairness check first.

## Was the draw fair?

Three checks, with limits set in the plan. They use only what was fixed before the colour was given.

| Check, White against Black | Limit | November 2019 | January 2013 |
| --- | ---: | ---: | ---: |
| Difference in rating | 1 point | <!--n:rating_new-->0.47 | <!--n:rating_old-->20.19 |
| Difference in share who won their previous game | 0.3 points | <!--n:prev_new-->0.09 | <!--n:prev_old-->2.18 |
| Regular players who almost always got White | 1% | <!--n:regular_new-->0.14% | <!--n:regular_old-->10.40% |
| | | **passes** | **fails** |

The 2013 games are there on purpose: a check that never fails proves nothing.

**One warning.** The small rating gap hides two larger ones: <!--n:after_white-->+4.9 points after a White game and
<!--n:after_black-->-3.8 after a Black game. The plan was extended with two backup checks for this, before any outcome was read.

## Does the answer hold?

Effect of a 10-point easier match on playing again, in points. The rule in the plan says no when the high end is below 1.

| Version | Effect | 95% interval |
| --- | ---: | ---: |
| **Main estimate** | <!--n:e_main-->+0.10 | <!--n:e_main_low-->-0.10 to <!--n:e_main_high-->+0.30 |
| Errors clustered by player and by game | <!--n:e_two-->+0.10 | <!--n:e_two_low-->-0.10 to <!--n:e_two_high-->+0.30 |
| Opponent's previous colour added | <!--n:e_opp-->+0.05 | <!--n:e_opp_low-->-0.16 to <!--n:e_opp_high-->+0.26 |
| Own rating added | <!--n:e_elo-->+0.08 | <!--n:e_elo_low-->-0.12 to <!--n:e_elo_high-->+0.28 |
| A different route: weaker opponents, not random | <!--n:e_gap-->+0.33 | <!--n:e_gap_low-->+0.28 to <!--n:e_gap_high-->+0.38 |

- **The two routes do not fully agree.** Weaker opponents bring back about 3 extra players per 1,000, the draw about 1. Both are
  far below 10. The draw decides, because opponents are not given at random.
- **Count players, not games.** The players were split into two random halves 1,000 times. A test that counts games found a
  "difference" in <!--n:aa_game-->49% of the splits; one that counts players, in <!--n:aa_player-->6%.
- **The next day.** Players whose first game of the day was White came back the next day
  slightly less often: <!--n:day-->-0.29 points (95% interval <!--n:day_low-->-0.58 to <!--n:day_high-->0.00). That is no sign that an easier
  start keeps people.

<details><summary>Effect of White on playing again, in each part of the data</summary>

| Part | Points | 95% interval |
| --- | ---: | ---: |
| First game in the data | <!--n:p_none-->-0.16 | <!--n:p_none_low-->-0.55 to <!--n:p_none_high-->+0.22 |
| Previous game with Black | <!--n:p_black-->-0.07 | <!--n:p_black_low-->-0.17 to <!--n:p_black_high-->+0.03 |
| Previous game with White | <!--n:p_white-->+0.16 | <!--n:p_white_low-->+0.06 to <!--n:p_white_high-->+0.26 |
| 1 minute | <!--n:t1-->+0.12 | <!--n:t1_low-->+0.02 to <!--n:t1_high-->+0.23 |
| 2 minutes + 1 second | <!--n:t2-->-0.24 | <!--n:t2_low-->-0.47 to <!--n:t2_high-->-0.01 |
| 3 minutes | <!--n:t3-->+0.03 | <!--n:t3_low-->-0.12 to <!--n:t3_high-->+0.18 |
| 3 minutes + 2 seconds | <!--n:t4-->-0.04 | <!--n:t4_low-->-0.29 to <!--n:t4_high-->+0.21 |
| 5 minutes | <!--n:t5-->+0.04 | <!--n:t5_low-->-0.12 to <!--n:t5_high-->+0.21 |
| 5 minutes + 3 seconds | <!--n:t6-->+0.11 | <!--n:t6_low-->-0.21 to <!--n:t6_high-->+0.43 |

Nine looks at the data, so one or two intervals can miss zero by chance. The effects after a White and after a Black game
have opposite signs, like the rating gaps above: read them together, not alone.

</details>

**The weakest point.** Games that never started are not in the files. Players who are given Black may leave before the first
move, and stay away for the hour, more often than players given White. If that happens in <!--n:hidden-->0.3% of the draws, about
<!--n:hidden_cases-->8,500 times in these three days, the answer changes from "no" to "not settled". The data cannot show it.
The result also stretches a <!--n:step-->3.5 point advantage to 10 points along a straight line.

## Traps in the data

1. **The draw has a memory.** The server looks at the last colour of both players. After a White game, a player gets White
   again in only <!--n:draw_low-->21% of games if the opponent comes from Black. So colours are compared only among
   players with the same previous colour and time control.
2. **Rematches are not drawn.** Colours simply swap. <!--n:rematch-->827,970 rows against the same opponent are left out.
3. **The file is not in time order.** Some games start up to <!--n:disorder-->36 seconds before the one above them, and
   in 2013 by more than an hour. The order comes from the clock.

Of <!--n:rows-->8,476,486 player-games, <!--n:counted-->5,304,128 count. The rest stay in `excluded_play` with the reason.

## How it works

```
database.lichess.org -> src/fetch.py -> data/games/*/*.parquet   one file per day, names replaced by numbers
                        src/build.py -> DuckDB
                          sql/01  fact_game, dim_time_control
                          sql/02  play: one row per player and game, with previous and next game; dim_player
                          sql/03  mart_play: rows that count; excluded_play: rows that do not, and why
                          sql/04  mart_coin, mart_coin_detail, mart_draw: was the draw fair?
                          sql/05  mart_readout, mart_gap, mart_day: the outcomes
                        src/analyse.py -> effect, intervals, checks, decision (reports/results.json)
                        src/export.py  -> decision note, figure, Excel test planner
```

**For the product team:** a one-page [decision note](docs/index.html) where the limit of 10 can be moved, and
[`test_planner.xlsx`](reports/test_planner.xlsx), which sizes the next test and reads its result with live formulas.

The tests run the SQL on hand-made games. One changes every game after a cut-off and checks that nothing before it moves;
one compares the estimates with a textbook regression; one plants a known effect 200 times and counts how often the interval
holds it; one feeds in an unfair draw and expects the analysis to stop.

## Run it

```bash
pip install -r requirements.txt
python src/build.py            # about 20 seconds; prints the checks
python src/analyse.py          # about 1 minute
python src/export.py
pytest
python -m http.server -d docs  # decision note on http://localhost:8000
```

The Parquet files are in the repository. `python src/fetch.py` makes them again from the source (a 1.25 GB download).

## Who did what

I set the direction, projects that answer what job ads ask for, and I answer for the result. The question, the plan, the
code and this text were drafted with an AI assistant (Claude). My own part is in
[`my-analysis/`](my-analysis): five SQL answers checked by `check.py`, a test in R, a written readout and an Excel summary.
It has not started yet; the folder says how far it is.

Data: [Lichess open database](https://database.lichess.org/), CC0. User names and links to games are not stored here.
Limits: one game, chess, over three days in 2019. The method carries over to another product; the number does not.
