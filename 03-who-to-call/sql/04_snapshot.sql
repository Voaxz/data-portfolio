-- One row per customer and month start: what was known on that morning, and what happened in the next 90 days.
-- Left side: only orders before the cutoff. Right side (next_*): only orders from the cutoff on. The two never mix.
create or replace table dim_cutoff as
with edge as (select min(invoice_date) as first_day, max(invoice_date) as last_day from line)
select cutoff,
       case when cutoff + 90 <= date '2010-12-01' then 'explore'
            when cutoff < date '2010-12-01'       then 'train only'
            else 'test' end as role                                     -- fixed in PLAN.md
from (select unnest(generate_series(date_trunc('month', first_day + 90), last_day - 90, interval 1 month))::date as cutoff from edge);

create or replace table mart_snapshot as
with past as (
    select c.cutoff, o.customer_id,
           count(*)                                                   as orders,
           count(*) filter (where o.order_date >= c.cutoff - 365)     as orders_365,
           min(o.order_date)                                          as first_order_date,
           max(o.order_date)                                          as last_order_date,
           median(o.gap)                                              as usual_gap,
           max(o.gap)                                                 as longest_gap,
           sum(o.amount) filter (where o.order_date >= c.cutoff - 365) as bought_365
    from dim_cutoff c
    join fact_order o on o.order_date < c.cutoff
    group by c.cutoff, o.customer_id
),
back as (
    select c.cutoff, r.customer_id, sum(r.amount) as returned_365
    from dim_cutoff c
    join fact_return r on r.return_date < c.cutoff and r.return_date >= c.cutoff - 365
    group by c.cutoff, r.customer_id
),
future as (
    select c.cutoff, o.customer_id, count(*) as next_orders, sum(o.amount) as next_amount, min(o.order_date) as next_order_date
    from dim_cutoff c
    join fact_order o on o.order_date >= c.cutoff and o.order_date < c.cutoff + 90
    group by c.cutoff, o.customer_id
)
select p.cutoff, p.customer_id, p.orders, p.orders_365, p.first_order_date, p.last_order_date,
       p.cutoff - p.last_order_date                                         as silent_for,
       p.usual_gap, p.longest_gap,
       round(greatest(coalesce(p.bought_365, 0) + coalesce(b.returned_365, 0), 0), 2) as sales_365,
       coalesce(f.next_orders, 0)                                           as next_orders,
       coalesce(f.next_amount, 0)                                           as next_amount,
       f.next_order_date,
       f.customer_id is null                                                as went_quiet
from past p
left join back b using (cutoff, customer_id)
left join future f using (cutoff, customer_id);
