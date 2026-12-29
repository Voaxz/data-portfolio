-- One fact, two dimensions. Input view: raw_game (month + the columns written by src/fetch.py).
-- A player number is only valid inside its month file, so month is part of every key.
create or replace table fact_game as
select month,
       game_id,
       epoch_ms(started::bigint * 1000)                         as started_at,
       white_id,
       black_id,
       case when white_half_points >= 0 then white_half_points / 2.0 end as white_score,
       case when white_elo > 0 then white_elo end               as white_elo,
       case when black_elo > 0 then black_elo end               as black_elo,
       case when base >= 0 then base || '+' || increment else 'none' end as time_control,
       time_forfeit,
       plies,
       tournament,
       bot
from raw_game
order by month, started_at, game_id;

-- speed: Lichess's own classes, by expected length = base + 40 x increment
create or replace table dim_time_control as
with t as (
    select distinct case when base >= 0 then base || '+' || increment else 'none' end as time_control,
           case when base >= 0 then base end           as base_seconds,
           case when base >= 0 then increment end      as increment_seconds
    from raw_game
)
select *,
       case when base_seconds is null                       then 'correspondence'
            when base_seconds + 40 * increment_seconds < 30   then 'ultrabullet'
            when base_seconds + 40 * increment_seconds < 180  then 'bullet'
            when base_seconds + 40 * increment_seconds < 480  then 'blitz'
            when base_seconds + 40 * increment_seconds < 1500 then 'rapid'
            else 'classical' end                       as speed,
       time_control in ('60+0', '120+1', '180+0', '180+2', '300+0', '300+3') as in_plan
from t;
