-- The outcomes, read only after mart_coin has passed. One row per stratum and colour: enough to redo the main estimate by hand.
create or replace table mart_readout as
select month, stratum, prev_color, time_control, color,
       count(*)                                   as plays,
       count(*) filter (where score = 1)          as wins,
       count(*) filter (where score = 0.5)        as draws,
       count(*) filter (where score = 0)          as losses,
       count(*) filter (where again_60)           as again
from mart_play
group by all;

-- Winning and playing again by the strength of the opponent, in bands of 100 rating points (0 = from 50 weaker to 49 stronger).
create or replace table mart_gap as
select month,
       greatest(-400, least(400, 100 * floor((opponent_elo - elo + 50) / 100.0)))::int as opponent_advantage,
       count(*)                                   as plays,
       100 * avg((score = 1)::int)                as win_share,
       100 * avg(again_60::int)                   as again_share
from mart_play
group by all;

-- Secondary measure: does the player come back the next day, by the colour of the first game of the day?
-- Only days whose next day is complete in the data; only first games that count under the rules of PLAN.md.
create or replace table mart_day as
with player_day as (
    select month, player_id, started_at::date as day, arg_min(game_id, (started_at, game_id)) as first_game_id
    from play
    group by all
),
last_day as (select month, max(started_at)::date as day from fact_game group by month)
select d.month, d.player_id, d.day, m.color, m.stratum, (n.player_id is not null) as next_day
from player_day d
join last_day l on l.month = d.month and d.day + 1 < l.day
join mart_play m on m.month = d.month and m.game_id = d.first_game_id and m.player_id = d.player_id
left join player_day n on n.month = d.month and n.player_id = d.player_id and n.day = d.day + 1;
