# Who should get a call this month?

A wholesaler's customers sign no contract. Nobody cancels; they just stop ordering. An account manager with time for 50
calls a month has to choose. This project compares simple lists with a model on <!--n:customers-->5,849 customers and
<!--n:orders-->32,764 orders of a real British gift wholesaler.

> **In progress.** Done: the question, the [plan](PLAN.md), the data model and its tests. Next: the result. The outcomes of the
> test year have not been read yet, so there is no finding here so far.

## The idea

The usual project on this data sorts customers into RFM groups or clusters and stops there. This one ends in a list of
50 names for each month and scores it the way a sales manager would: how much of the sales that went quiet did the list find,
and how many calls went to people who would have ordered anyway?

One fixed rule already looks weak. In the months used for exploration, <!--n:back-->42% of customers who had been silent for
90 to 119 days ordered again within the next 90 days. A rule that calls them lost would be wrong four times in ten.

## Traps in the data

1. **Nine days are in the file twice.** The workbook has a sheet per year, and both hold 1 to 9 December 2010. Stacking the sheets counts
   <!--n:copy_invoices-->1,088 invoices, £<!--n:copy-->377,488, a second time.
2. **Two of the twenty biggest customers are typing errors.** The usual recipe drops cancelled invoices but keeps the
   sale they cancel. One customer ranks number <!--n:rank_a-->8 on an order of £<!--n:fake_a-->168,470 that lived for twelve minutes, another number
   <!--n:rank_b-->19 on £<!--n:fake_b-->77,184 that lived for sixteen. Here every sale is matched with its own same-day cancellation: £<!--n:undone-->405,350
   of orders never happened.
3. **Accounts are corrected by hand.** <!--n:moved-->76 times a "Manual" line takes money off a customer, and within the hour the same
   amount appears with no customer number: £<!--n:moved_sum-->141,729 in all. So sales are counted from goods only, not from corrections.
4. **The first customers are not new.** The file starts in December 2009, and <!--n:first_month-->949 customers "arrive" that month, against
   about <!--n:usual_month-->171 in a usual month later. They were customers before. `dim_customer.seen_from_start` marks them.
5. **Repeated lines cannot simply be deleted.** Deleting duplicates is a common step. But when a product is on an invoice twice
   at the same price, the quantity is the same in only <!--n:same-->52% of cases; for two different products on one invoice it
   is <!--n:chance-->31% anyway. Some repeats may be errors, and nothing in the file tells which. They stay, and the plan has a backup check without them.

From £<!--n:raw-->19.3 million in the raw file, £<!--n:sales-->16.4 million of customer sales remain. The largest part left out,
£<!--n:no_customer-->2.6 million, has no customer number. `mart_bridge` lists every step, and a test checks that the steps add up to the penny.

## How it works

```
archive.ics.uci.edu -> src/fetch.py -> data/lines/*.parquet   the two sheets, all <!--n:lines-->1,067,371 lines, unchanged
                       src/build.py -> DuckDB
                         sql/01  line, dim_code: types, kinds of codes, second copies
                         sql/02  undone_line, mart_line, excluded_line (with the reason), mart_bridge
                         sql/03  fact_order (one customer, one day), fact_return, dim_customer
                         sql/04  mart_snapshot: each customer on each month start, before | the next 90 days
```

The tests run the SQL on hand-made invoices. One changes every line after a cut-off and checks that nothing known on that
morning moves.

## Run it

```bash
pip install -r requirements.txt
python src/build.py      # a few seconds; prints the bridge from the raw file to customer sales
pytest
```

`python src/fetch.py` downloads the workbook again (44 MB) and rebuilds the Parquet files.

## Who did what

I set the direction, projects that answer what job ads ask for, and I answer for the result. The question, the plan, the code
and this text were drafted with an AI assistant (Claude). My own part, in a `my-analysis/` folder, comes after the result.

Data: Chen, D. (2012). [Online Retail II](https://doi.org/10.24432/C5CG6D). UCI Machine Learning Repository.
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changes: stored as Parquet, columns renamed and typed; cleaning as described above.
Limits: one company, two years, 2009 to 2011, and no record of who was called.
