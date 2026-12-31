-- Q1. November 2019, the six time controls of the plan: how many games does each have, how often does the clock end the
-- game, and how long is a game?
-- Table: fact_game (one row per game). The six are the rows of dim_time_control where in_plan is true.
-- Return 4 columns: time_control, games, percent of games with time_forfeit = true (1 decimal), average plies (1 decimal).
-- Most games first.

