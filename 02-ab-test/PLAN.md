# Analysis plan

Written before the test data was downloaded. This file is committed first; the November 2019 games are opened only after
that commit is on GitHub. Every later change goes under "Changes" at the end, with its date and reason.

## Decision

Players leave after losing. Should a product team spend effort on making matches easier in order to keep them?

A dashboard compares players after a win with players after a loss. That comparison is not an experiment: tired or
annoyed players both lose more and leave more. A fair test needs something that changes the chance of winning at random.

## The experiment that is already there

In a quick-pairing chess game on Lichess in 2019 the server, not the player, chose the colours. White wins slightly more
often. So every game is a small A/B test: a player gets the easier side or the harder side.

## Data

| Role | File from database.lichess.org (CC0) | Part used |
| --- | --- | --- |
| Exploration, already seen | `lichess_db_standard_rated_2019-10.pgn.zst` | first 921,796,572 bytes |
| **Test, not opened yet** | `lichess_db_standard_rated_2019-11.pgn.zst` | first 1,250,000,000 bytes, taken once |
| Check of the coin toss | `lichess_db_standard_rated_2013-01.pgn.zst` | whole month |

What October showed, so that a reader knows what was known when this plan was written:

- 80.6% start another game within an hour after a win and 75.8% after a loss.
- White raises the chance of winning by 3.3 points. Its effect on playing again was -0.05 points (95% interval -0.13 to +0.03).
- Players who started the day with Black came back the next day 0.4 points more often. This may be chance.

October is used to write and test the code. No number from October answers the question in the README.

## Who is counted

One row is one player in one game. A row counts when all of these hold:

1. the game is not part of a tournament, swiss or simul, and neither player is a bot;
2. the time control is 60+0, 120+1, 180+0, 180+2, 300+0 or 300+3 (seconds + increment);
3. both players have a rating, and the game has a result;
4. the opponent is not the opponent of the player's previous game (in a rematch the colours are swapped, not drawn);
5. the game starts at least 60 minutes before the last game in the data.

Rows left out are kept in a table with the reason.

## Groups and measures

- **Groups:** White and Black.
- **Strata:** colour of the player's previous game in the data (none, Black, White) x time control: 18 strata. The server
  tends to alternate colours, so White and Black are compared only inside a stratum. The previous game can be of any kind.
- **Main measure, `again_60`:** the player starts another game, of any kind, within 60 minutes of the start of this one.
- **First step:** won the game (a draw is not a win).
- **Secondary measure:** the player plays on the next day (UTC), by the colour of the first game of the day, if that game
  counts under the rules above. Only days whose next day is complete in the data are used.

## Estimate

- The effect is the slope on White in a least-squares fit with one intercept per stratum. The same formula is used for
  every measure. The plain White minus Black difference is shown next to it.
- 95% intervals use standard errors clustered by player. A second version, clustered by player and by game, is a backup check.
- The effect of an easier match is (effect on playing again) / (effect on winning) x 10 points: what happens to playing
  again when the chance of winning rises by 10 points. This assumes that colour changes playing again only through the result.
- What the dashboard would predict for the effect of colour: for wins, draws and losses, the effect of White on the share of
  that result times the plain rate of playing again after it, added up.

## Checks that must pass before the result is read

Within strata, on the November rows that count:

| Check | Limit |
| --- | --- |
| Rating of White minus rating of Black | under 1 point in size |
| Share who won their previous game, White minus Black | under 0.3 points in size |
| Players with 20 or more games who had White in at least 90% of them | under 1% |

If one fails, the work stops there and the README says so. The same checks run on January 2013, when the draw is known to
have been uneven; they should fail there. That shows the checks can fail.

## Decision rule

- Upper end of the 95% interval for a 10-point easier match **below 1 point**: do not spend effort on easier matches to
  keep players.
- Lower end **above 1 point**: worth a real product test.
- Anything else: this data does not settle it.

The limit of 1 point is an assumption about what would pay for the work; the reader can change it on the page. If the
interval for the effect of White also leaves out the value the dashboard predicts, the README says that the dashboard
number does not answer this question.

Only the main measure decides. With about 5 million rows its standard error should be near 0.04 points, so a true effect
as large as the dashboard predicts (0.16 points) would be found about 98 times in 100.

## Also reported, never used to decide

- the effect in each time control and after each previous colour;
- the secondary measure;
- a fake test (A/A): players split at random 1,000 times, analysed once per game and once per player, to show how often
  each way reports a difference that is not there;
- the slope of winning and of playing again on the opponent's rating advantage, adjusted for time control, own rating, and
  previous colour and result. Opponents are not drawn at random, so this is observational;
- games that never started are not in the files. A player who sees Black and leaves before the first move is invisible.
  The README will say how large that share would have to be to change the decision.

## Limits known in advance

Chess is not a puzzle game and the data is from 2019. The method carries over to another product; the number does not.

## Changes

**30 December 2026, after the checks and before any outcome was read.** The November rows pass the three checks. A closer
look at the draw, using only things fixed before the game, showed two facts that October had not shown:

- The server looks at the previous colour of both players, not only of one.
- White's rating is 0.5 points higher overall, but this is +4.9 after a White game and -3.8 after a Black game. The two
  nearly cancel. Colour history does not explain them.

The groups, the main estimate and the decision rule stay as they are. Two backup checks are added: the same estimate with
the opponent's previous colour added to the strata, and with the player's own rating (bands of 100 points) added. The README
will show both next to the main result. The effect after each previous colour will carry a warning about the rating gap.

**31 December 2026, the result.** The analysis code was committed first (9037782) after it had repeated the October numbers
above; then it was run on November. Nothing in the plan was changed. One detail was left open above and is fixed in that
code: for the opponent's rating advantage, "own rating" means bands of 100 points.
