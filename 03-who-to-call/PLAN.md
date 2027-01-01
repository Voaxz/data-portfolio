# Analysis plan

Written on 1 January 2027, before any outcome of the test year was read. Later changes go under "Changes" at the end, with
date and reason.

## Decision

A wholesaler of gifts has one account manager with time for 50 calls a month. Customers sign no contract, so nobody says
goodbye: they just stop ordering. **On the first day of each month, which 50 customers should get a call?**

## What was known when this was written

The file is public and covers 1 December 2009 to 9 December 2011. Cleaning needed all of it, so yearly and monthly totals, new
customers per month and the biggest customers were seen for both years. What was not read: who went quiet after a month start from
October 2010 on. `mart_snapshot` holds those rows, and no query has used their outcome columns.

| Month starts | Role |
| --- | --- |
| March to September 2010 | Exploration. Their 90-day outcomes end before 1 December 2010. |
| October and November 2010 | Training only. Their outcomes reach into the test year. |
| **December 2010 to September 2011** | **Test: 10 monthly lists. Not read yet.** |

From the exploration months, 50 calls a month, no customer called twice within 90 days:

| List | Went quiet | Sales at stake found per 100 calls |
| --- | ---: | ---: |
| Biggest customers | 11% | £101,000 |
| Silent for 90 days, biggest first | 43% | £89,000 |
| Silent for 60 days, biggest first | 32% | £110,000 |
| Silent for twice their usual gap, biggest first | 27% | £93,000 |
| Perfect foresight | 100% | £295,000 |

So no simple rule is far ahead in pounds. They differ in how many calls are wasted. These figures come from
a quick rehearsal; the code of the next stage must reproduce them before it is run on the test months.

## Definitions

- **Order:** all goods one customer buys on one day. Lines undone on the same day never happened.
- **Can be called:** last order at most 180 days ago, and sales above zero in the last 365 days. A customer on a list cannot
  be on another one for 90 days.
- **Went quiet:** no order in the 90 days from the month start.
- **Sales at stake:** sales after returns in the 365 days before the month start. This is a size, not a promise: nobody knows
  how much of it a call would save.

## Lists that are compared

1. Biggest customers by sales at stake.
2. Silent for 90 days or more, biggest first. This is the common fixed rule.
3. Silent for 60 days or more, biggest first. **This is the rule to beat.** It found the most in exploration.
4. Silent for at least twice the customer's own usual gap (the median), biggest first. After a single order there is no gap yet,
   so 60 days stands in; gaps under 14 days count as 14.
5. RFM: customers in the top two fifths by number of orders and by sales, longest silence first.
6. A logistic model of going quiet, times sales at stake. Inputs: days of silence, silence against the usual gap, number of
   orders, sales, days since the first order.

The model for a month start learns only from month starts whose 90 days were already over on that morning.

## Measure and decision rule

- **Main measure:** sales at stake of the listed customers who went quiet, per 100 calls, over the ten test months together.
- **Second measure:** share of calls to customers who would have ordered anyway.
- 95% intervals come from 1,000 bootstrap samples of customers, all months of a customer together.
- **Use the model** only if it finds at least 10% more than list 3 and the interval of the difference is above zero.
  Otherwise the advice is the simplest list, and the README says that the model did not pay.
- Backup checks: 25 and 100 calls a month; 60 and 120 days for "quiet"; without the five biggest finds; repeated lines
  removed; customers with one order left out.

## What this cannot show

There is no record of calls and no experiment. The project can say who is about to go quiet, not whom a call brings back. The result will
be given as a break-even: the share of calls that must succeed to pay for the list.

## Changes

None yet.
