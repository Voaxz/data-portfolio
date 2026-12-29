-- One row per player per game: every game appears twice, once from each side of the board.
create or replace table play as
with side as (
    select month, game_id, started_at, time_control, tournament, bot,
           white_id as player_id, black_id as opponent_id, 'white' as color,
           white_score as score, white_elo as elo, black_elo as opponent_elo
    from fact_game
    union all
    select month, game_id, started_at, time_control, tournament, bot,
           black_id, white_id, 'black',
           1 - white_score, black_elo, white_elo
    from fact_game
),
ordered as (
    -- The files are not sorted by start time, so the order comes from the clock; game_id only breaks ties.
    select *,
           lag(color)        over w as prev_color,
           lag(score)        over w as prev_score,
           lag(opponent_id)  over w as prev_opponent_id,
           lag(started_at)   over w as prev_started_at,
           lead(started_at)  over w as next_started_at
    from side
    window w as (partition by month, player_id order by started_at, game_id)
)
select *,
       -- a break of more than 60 minutes between two starts opens a new session
       count(*) filter (where prev_started_at is null or started_at - prev_started_at > interval 60 minute)
           over (partition by month, player_id order by started_at, game_id) as session_no,
       coalesce(next_started_at - started_at <= interval 60 minute, false)   as again_60
from ordered;

create or replace table dim_player as
select month, player_id,
       min(started_at)                  as first_seen_at,
       count(*)                         as games,
       arg_min(elo, (started_at, game_id)) as first_elo
from play
group by month, player_id;
