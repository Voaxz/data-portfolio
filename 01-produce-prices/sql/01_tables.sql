-- Star schema: one fact, two dimensions. Input views: df (cleaned bulletins), cat (product catalogue).
create or replace table dim_product as
select product_id, name_tr, name_en, grp, unit, storable = 1 as storable
from cat
where product_id in (select product_id from df);

create or replace table fact_price as
select day::date as day, product_id::int as product_id, low, mid, high
from df
where reason = ''
order by product_id, day;

-- Nothing disappears silently: every excluded row stays here with its reason.
create or replace table excluded_price as
select day::date as day, product_id::int as product_id, low, high, reason
from df
where reason <> ''
order by day, product_id;

create or replace table dim_date as
select d::date                         as day,
       date_trunc('week', d)::date     as week,
       year(d)                         as year,
       month(d)                        as month,
       isoyear(d)                      as iso_year,
       weekofyear(d)                   as iso_week
from generate_series((select min(day) from fact_price)::timestamp,
                     (select max(day) from fact_price)::timestamp, interval 1 day) t(d);
