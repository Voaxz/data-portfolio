-- PLAN.md, "Who is counted". Each row gets the first reason that applies; nothing disappears silently.
create or replace temp table labelled as
with last_game as (select month, max(started_at) as last_at from fact_game group by month)
select p.*,
       case when p.tournament                                       then 'tournament'
            when p.bot                                              then 'bot'
            when not t.in_plan                                      then 'other time control'
            when p.score is null                                    then 'no result'
            when p.elo is null or p.opponent_elo is null            then 'no rating'
            when p.opponent_id = p.prev_opponent_id                 then 'same opponent as before'
            when p.started_at > l.last_at - interval 60 minute      then 'last 60 minutes'
       end as reason
from play p
join dim_time_control t using (time_control)
join last_game l using (month);

create or replace table excluded_play as
select month, game_id, player_id, color, reason from labelled where reason is not null;

create or replace table mart_play as
select month, game_id, player_id, opponent_id, started_at, color,
       coalesce(prev_color, 'none')                  as prev_color,
       time_control,
       coalesce(prev_color, 'none') || ' ' || time_control as stratum,
       elo, opponent_elo, score, prev_score, session_no, again_60
from labelled
where reason is null;
drop table labelled;
