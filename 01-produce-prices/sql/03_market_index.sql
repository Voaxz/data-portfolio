-- How expensive is the market as a whole?
-- Seasonal products enter dear and leave cheap, so a chained index of everything drifts.
-- The level therefore uses only products quoted in (almost) every week.
create or replace table year_round as
select product_id
from mart_weekly
group by product_id
having count(*) >= 0.97 * (select count(distinct week) from mart_weekly);

create or replace table mart_market as
with panel as (
    select week, avg(ln(price)) as ln_level, count(*) as products
    from mart_weekly join year_round using (product_id)
    group by week
),
-- Year-on-year: each product against itself 52 weeks earlier, then the geometric mean.
yoy as (
    select a.week, exp(avg(ln(a.price / b.price))) - 1 as yoy, count(*) as matched
    from mart_weekly a
    join mart_weekly b on b.product_id = a.product_id and b.week = a.week - interval 364 day
    group by a.week
)
select p.week, p.ln_level, p.products,
       -- one full year, centred: removes the season, leaves the price level
       avg(p.ln_level) over (order by p.week rows between 26 preceding and 26 following) as ln_trend,
       y.yoy, y.matched
from panel p left join yoy y using (week)
order by p.week;
