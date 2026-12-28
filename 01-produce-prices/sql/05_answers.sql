-- The questions a purchasing desk asks, one view each.

-- 1. When is each product cheap, when is it dear, and how much does the season matter?
create or replace view v_calendar as
select p.product_id, p.name_tr, p.name_en, p.grp,
       arg_min(s.iso_week, s.season)              as cheapest_week,
       arg_max(s.iso_week, s.season)              as dearest_week,
       exp(max(s.season) - min(s.season))         as dearest_over_cheapest
from mart_season s join dim_product p using (product_id)
group by all
having count(*) >= 50;                            -- year-round products only

-- 2. What moved this week, and is that normal for this product?
create or replace view v_movers as
with hist as (
    select product_id, quantile_cont(abs(wow), 0.95) as usual_limit
    from mart_weekly where wow is not null group by product_id
)
select m.week, p.name_tr, p.name_en, m.prev_price, m.price, m.wow, h.usual_limit,
       abs(m.wow) > h.usual_limit as unusual
from mart_weekly m
join hist h using (product_id)
join dim_product p using (product_id)
where m.week = (select max(week) from mart_weekly) and m.wow <> 0;

-- 3. How wide is the same-day range? (highest / lowest quoted price)
create or replace view v_spread as
select year(day) as year, median(high / low) as high_over_low
from fact_price group by 1;

-- 4. Is today's price high for the time of year? Against the same week in earlier years, inflation removed.
create or replace view v_today as
with last as (select max(week) as week from mart_weekly),
own as (
    select m.product_id, avg(ln(m.price) - k.ln_level) as own_level
    from mart_weekly m join mart_market k using (week)
    where m.week > (select week from last) - interval 364 day
    group by m.product_id having count(*) >= 26
)
select p.product_id, p.name_tr, p.name_en, p.grp, p.unit, m.low, m.price, m.high,
       exp(ln(m.price) - k.ln_level - o.own_level) - 1 as vs_own_year,
       b.price as price_year_ago, m.price / b.price - 1 as yoy
from last
join mart_weekly m using (week)
join mart_market k using (week)
join dim_product p using (product_id)
left join own o using (product_id)
left join mart_weekly b on b.product_id = m.product_id and b.week = m.week - interval 364 day;
