-- Every invoice line of both sheets, typed and labelled. Nothing is removed here.
-- Input view: raw_line (the columns written by src/fetch.py).

-- Codes that are not goods. Every other code must look like a product; a test fails when a new kind of code turns up.
create or replace table dim_code as
select distinct trim(upper(stock_code)) as product_code,
       case when regexp_matches(trim(upper(stock_code)), '^[0-9]{5}[A-Z]*$')
              or trim(upper(stock_code)) like 'DCGS%'
              or trim(upper(stock_code)) in ('SP1002', 'PADS')                           then 'product'
            when trim(upper(stock_code)) in ('POST', 'DOT', 'C2', 'C3')                  then 'delivery'
            when trim(upper(stock_code)) in ('M', 'ADJUST', 'ADJUST2', 'D', 'B')         then 'correction'
            when trim(upper(stock_code)) in ('BANK CHARGES', 'AMAZONFEE', 'CRUK')        then 'fee'
            when trim(upper(stock_code)) like 'GIFT%'                                    then 'voucher'
            when trim(upper(stock_code)) in ('S', 'TEST001', 'TEST002')                  then 'sample or test'
            else 'unknown' end as kind
from raw_line;

-- The two sheets overlap: 1 to 9 December 2010 is in both. An invoice found in both counts once, from the second sheet.
create or replace table line as
with both_sheets as (
    select invoice from raw_line group by invoice having count(distinct sheet) = 2
)
select r.sheet * 10000000 + r.excel_row          as line_id,
       r.invoice,
       r.invoiced_at,
       r.invoiced_at::date                       as invoice_date,
       trim(upper(r.stock_code))                       as product_code,
       c.kind,
       r.description,
       r.quantity,
       r.price,
       round(r.quantity * r.price, 2)            as amount,
       r.customer_id,
       r.country,
       r.invoice like 'C%'                       as is_cancellation,
       r.sheet = 1 and b.invoice is not null     as is_second_copy
from raw_line r
join dim_code c on c.product_code = trim(upper(r.stock_code))
left join both_sheets b on b.invoice = r.invoice;
