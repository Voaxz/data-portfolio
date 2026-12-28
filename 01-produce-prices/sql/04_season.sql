-- Seasonal profile: how far a product usually stands from the market level in each ISO week.
-- Median over the years, so one crisis year does not bend the curve.
create or replace table mart_season as
with rel as (
    select m.product_id, isoyear(m.week) as y, weekofyear(m.week) as iso_week,
           ln(m.price) - k.ln_trend as rel
    from mart_weekly m join mart_market k using (week)
),
own as (   -- the product's own yearly mean, only for years with enough weeks
    select product_id, y, avg(rel) as mean_rel, count(*) as n
    from rel group by all having count(*) >= 12
)
select r.product_id, r.iso_week,
       median(r.rel - o.mean_rel) as season,       -- log points around the product's own year
       count(*)                   as years
from rel r join own o using (product_id, y)
group by all
having count(*) >= 3
order by r.product_id, r.iso_week;
