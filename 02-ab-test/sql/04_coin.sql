-- Was the colour a fair draw? Compares things that were fixed BEFORE the colour was given. No outcome is read here.
-- Weight n_white * n_black / n of a stratum = least squares with one intercept per stratum (PLAN.md, "Estimate").
create or replace table mart_coin as
with cell as (
    select month, stratum,
           count(*) filter (where color = 'white')                              as n_w,
           count(*) filter (where color = 'black')                              as n_b,
           avg(elo) filter (where color = 'white') - avg(elo) filter (where color = 'black') as d_elo,
           count(prev_score) filter (where color = 'white')                     as p_w,
           count(prev_score) filter (where color = 'black')                     as p_b,
           avg((prev_score = 1)::int) filter (where color = 'white')
             - avg((prev_score = 1)::int) filter (where color = 'black')        as d_prev
    from mart_play
    group by month, stratum
),
gap as (
    select month,
           sum(d_elo * n_w * n_b / (n_w + n_b)) filter (where n_w > 0 and n_b > 0)
             / sum(n_w * n_b / (n_w + n_b))     filter (where n_w > 0 and n_b > 0)        as rating_gap,
           100 * sum(d_prev * p_w * p_b / (p_w + p_b)) filter (where p_w > 0 and p_b > 0)
             / sum(p_w * p_b / (p_w + p_b))            filter (where p_w > 0 and p_b > 0) as prev_win_gap
    from cell
    group by month
),
regular as (
    select month, player_id, avg((color = 'white')::int) as white_share
    from mart_play
    group by month, player_id
    having count(*) >= 20
),
one_sided as (
    select month, count(*) as players, 100 * avg((white_share >= 0.9)::int) as share
    from regular
    group by month
)
select month, 'rating gap' as measure, 'rating points' as unit, rating_gap as value, 1.0 as max_size,
       coalesce(abs(rating_gap) < 1.0, false) as passes
from gap
union all
select month, 'previous win gap', 'percentage points', prev_win_gap, 0.3, coalesce(abs(prev_win_gap) < 0.3, false) from gap
union all
select month, 'one-sided regulars', 'percent of players', share, 1.0, share < 1.0 from one_sided
order by month, measure;
