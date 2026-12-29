# Do easier matches keep players?

Players leave after losing, so product teams are tempted to make matches easier. This project tests that idea with
<!--n:games-->4,238,243 real online chess games, in which the server hands out a small advantage by a draw.

> **Status: in progress.** The [analysis plan](PLAN.md), the data, the tables and the check of the draw are done. The effect
> on players has **not been calculated yet**, so there is no result here.

## The idea

Comparing players after a win with players after a loss is not an experiment: a tired player both loses more and leaves
more. A fair answer needs something that changes the chance of winning at random. In quick games on Lichess in 2019 the
server chose who played White, and White wins slightly more often. Every game is therefore a small A/B test.

The usual A/B portfolio project runs one test on two ready-made groups. Here the plan was published before the test data was
opened, and the draw has to prove that it was fair before anyone looks at the result.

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
```

The tests run the SQL on hand-made games. One changes every game after a cut-off and checks that nothing before it moves;
one compares the SQL with a regression; one feeds in an unfair draw and expects the check to catch it.

## Run it

```bash
pip install -r requirements.txt
python src/build.py            # about 15 seconds; prints the checks
pytest
```

The Parquet files are in the repository. `python src/fetch.py` makes them again from the source (a 1.25 GB download).

## Who did what

I set the direction, projects that answer what job ads ask for, and I answer for the result. The question, the plan, the
code and this text were drafted with an AI assistant (Claude). My own part will go into a `my-analysis/` folder when the
analysis is finished; it has not started.

Data: [Lichess open database](https://database.lichess.org/), CC0. User names and links to games are not stored here.
Limits: one game, chess, in 2019.
