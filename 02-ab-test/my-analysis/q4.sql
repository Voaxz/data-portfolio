-- Q4. How long is a sitting? Use only games that started on 1 November 2019. A new session starts at a player's first game
-- of that day, and whenever more than 30 minutes have passed since the start of that player's previous game.
-- Table: play. Its column session_no uses 60 minutes, so it will not help here.
-- Return 1 row, 3 columns: sessions, average games per session (2 decimals), games in the longest session.
-- Hint: mark each start of a session with 1, then a running sum() over (...) numbers the sessions.

