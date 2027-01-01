-- An order is one customer on one day: people split a basket over several invoices.
create or replace table fact_order as
select customer_id,
       invoice_date                                                                       as order_date,
       count(distinct invoice)                                                            as invoices,
       count(distinct product_code)                                                       as products,
       round(sum(amount), 2)                                                              as amount,
       lag(invoice_date) over (partition by customer_id order by invoice_date)            as prev_order_date,
       invoice_date - lag(invoice_date) over (partition by customer_id order by invoice_date) as gap,
       row_number() over (partition by customer_id order by invoice_date)                 as order_no
from mart_line
where not is_return
group by customer_id, invoice_date;

create or replace table fact_return as
select customer_id, invoice_date as return_date, round(sum(amount), 2) as amount
from mart_line
where is_return
group by customer_id, invoice_date;

-- seen_from_start: first order in the first 90 days of the file. These customers look new but most are not.
create or replace table dim_customer as
select o.customer_id,
       min(order_date)                                                                    as first_order_date,
       max(order_date)                                                                    as last_order_date,
       count(*)                                                                           as orders,
       min(order_date) < (select min(invoice_date) from line) + 90                        as seen_from_start,
       (select arg_max(l.country, l.line_id) from mart_line l where l.customer_id = o.customer_id) as country
from fact_order o
group by o.customer_id;
