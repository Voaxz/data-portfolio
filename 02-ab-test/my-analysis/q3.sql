-- Q3. After a win, a draw and a loss: how often does a player change the time control in the next game?
-- Table: play (one row per player per game). Look at games with time control 180+0 that started on 2 November 2019.
-- The next game can be of any kind and on any later day. Leave out rows with no score or no next game.
-- Return 3 columns: score, games, percent whose next game has another time control (1 decimal). Win first, loss last.
-- Hint: lead(...) over (partition by ... order by started_at, game_id)

