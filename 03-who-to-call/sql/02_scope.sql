-- Which lines say something about what a customer bought? mart_line keeps them, excluded_line keeps the rest with the reason.

-- Sales undone on the day they were made: typing errors and orders that never left. Each cancellation line undoes one sale line
-- of the same customer, day, product, quantity and price. The n-th cancellation goes with the n-th sale, so nothing is used twice.
-- A cancellation entered just before a new bill for the same goods also counts: the older sale then stands, and there is no new order.
create or replace table undone_line as
with side as (
    select line_id, customer_id, invoice_date, product_code, abs(quantity) as units, price, is_cancellation,
           row_number() over (partition by customer_id, invoice_date, product_code, abs(quantity), price, is_cancellation
                              order by invoiced_at, line_id) as n
    from line
    where not is_second_copy and customer_id is not null and kind = 'product' and price > 0
      and (quantity > 0) = (not is_cancellation)
),
by_product as (
    select s.line_id as sale_id, c.line_id as cancel_id
    from side s
    join side c using (customer_id, invoice_date, product_code, units, price, n)
    where not s.is_cancellation and c.is_cancellation
),
-- Some errors are reversed with one "Manual" line for the same amount, within the hour, instead of the product code.
manual as (
    select line_id, customer_id, invoice_date, invoiced_at, -amount as amount,
           row_number() over (partition by customer_id, invoice_date, amount order by invoiced_at, line_id) as n
    from line
    where not is_second_copy and customer_id is not null and product_code = 'M' and amount < 0
),
open_sale as (
    select line_id, customer_id, invoice_date, invoiced_at, amount,
           row_number() over (partition by customer_id, invoice_date, amount order by invoiced_at, line_id) as n
    from line
    where not is_second_copy and customer_id is not null and kind = 'product' and amount > 0
      and line_id not in (select sale_id from by_product)
),
by_amount as (
    select s.line_id as sale_id, m.line_id as cancel_id
    from open_sale s
    join manual m using (customer_id, invoice_date, amount, n)
    where m.invoiced_at between s.invoiced_at and s.invoiced_at + interval 60 minute
)
select sale_id as line_id, cancel_id as partner_id, 'product' as matched_by from by_product
union all select cancel_id, sale_id, 'product' from by_product
union all select sale_id, cancel_id, 'amount'  from by_amount
union all select cancel_id, sale_id, 'amount'  from by_amount;

create or replace table labelled_line as
select l.*,
       case when l.is_second_copy          then 'second copy of an invoice'
            when l.customer_id is null     then 'no customer number'
            when u.line_id is not null     then 'undone on the same day'
            when l.kind <> 'product'       then 'not a product: ' || l.kind
            when l.price = 0               then 'free of charge'
       end as reason
from line l
left join undone_line u using (line_id);

create or replace table mart_line as
select line_id, customer_id, invoice, invoiced_at, invoice_date, product_code, quantity, price, amount, country,
       amount < 0 as is_return
from labelled_line where reason is null;

create or replace table excluded_line as
select line_id, customer_id, invoice, invoice_date, product_code, amount, reason
from labelled_line where reason is not null;

-- From the sum of the raw file to the sales this project works with. The steps add up to the penny; a test checks it.
create or replace table mart_bridge as
select 0 as step, 'both sheets, as downloaded' as item, count(*) as lines, round(sum(amount), 2) as amount from labelled_line
union all
select 1, reason, -count(*), -round(sum(amount), 2) from excluded_line group by reason
union all
select 2, 'returns (inside the total below)', count(*), round(sum(amount), 2) from mart_line where is_return
union all
select 3, 'customer sales after returns', count(*), round(sum(amount), 2) from mart_line;
