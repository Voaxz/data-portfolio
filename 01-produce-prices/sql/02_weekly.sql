-- Weekly mart: the median of the week's bulletins, so one odd day cannot move a week.
create or replace table mart_weekly as
with w as (
    select date_trunc('week', day)::date as week, product_id,
           median(mid) as price, median(low) as low, median(high) as high, count(*) as bulletins
    from fact_price
    group by all
)
select w.*,
       lag(price) over p                                       as prev_price,
       date_diff('day', lag(week) over p, week)                as gap_days,
       case when date_diff('day', lag(week) over p, week) = 7
            then price / lag(price) over p - 1 end             as wow
from w
window p as (partition by product_id order by week)
order by product_id, week;
