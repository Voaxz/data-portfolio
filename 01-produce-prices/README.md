# When to buy, and what a forecast is worth

Price intelligence for a hotel or restaurant purchasing desk, built on every price bulletin of the Izmir wholesale
fruit and vegetable market since 2015: <!--n:prices-->281,477 quoted prices on <!--n:days-->3,047 market days.

![Buying calendar: each row is a product, each column a week; green is cheap, purple is dear](reports/calendar.png)

## What I found

A buyer has three levers. They are not equally strong.

| Lever | Size | Meaning |
| --- | --- | --- |
| Season | <!--n:season-->1.7x | A typical product costs this much more in its dearest week than in its cheapest. <!--n:triple-->12 products of 81 triple or more. |
| Same-day range | <!--n:spread-->1.9x | Highest against lowest quote for one product on one day in 2026. Part of it is quality, part of it is bargaining. |
| Timing | <!--n:rule-->1.2% | Saved by stocking up for four weeks when the forecast says so, on 14 products that keep. Perfect foresight would save <!--n:perfect-->4.6%. |

**So the menu matters far more than the forecast.** The forecast is still useful for budgets: eight weeks ahead it cuts the
average error from <!--n:naive8-->37% to <!--n:model8-->30%, four weeks ahead from <!--n:naive4-->23% to <!--n:model4-->21%.
The gain at four and eight weeks holds in each of the eight test years. One week ahead the forecast is no better than
assuming that nothing changes: almost half of the weekly prices (47%) do not move at all.

## Three traps in the data

1. **The published average is not an average.** In every one of the bulletins it is exactly the midpoint of low and high.
   Nothing here is a traded price, so I report ranges.
2. **Four bulletins are wrong.** On 1 May 2017, 1 September 2017, 29 October 2018 and 1 May 2020 many products jumped for one
   day and returned to exactly the old price. All four are public holidays. They are excluded, not deleted: see `excluded_price`.
3. **Tomatoes changed their name.** The main tomato series stops on 7 October 2025 and continues the next day under a new
   code. Without `data/recodes.csv` tomatoes would silently drop out of every current report.

## How it works

```
Izmir open data API -> src/fetch.py -> data/raw/*.jsonl
                       src/build.py    -> DuckDB star schema and marts (sql/01-04)
                       src/forecast.py -> yearly walk-forward test, forecast, buying rule (sql/05)
                       src/export.py   -> Excel report, dashboard data, Power BI files
```

- **Season** is measured against the market level of the products quoted all year round, so inflation (134% in 2022) does
  not leak into it. A plain chained index would drift, because seasonal products enter dear and leave cheap.
- **Forecasts** for a year come from models that saw only earlier years. A test changes every price after a cut-off date
  and checks that no feature before it moves.
- **Intervals** come from the model's own past errors. The 80% band held the real price in 77 to 78% of cases.
- **The buying rule** charges 1% a week for money and spoilage. Without that cost, stocking up would look better than it is.

Limits: one market, quoted prices, no quantities. The same-day range cannot be split into quality and bargaining.

## Run it

```bash
pip install -r requirements.txt
python src/build.py && python src/forecast.py && python src/export.py   # about 30 seconds
pytest
python -m http.server -d docs                                           # dashboard on http://localhost:8000
```

`python src/fetch.py` adds the days published since the last run.

## Who did what

I set the direction, projects that answer what job ads ask for, and I answer for the result. The question, the pipeline and
this text were drafted with an AI assistant (Claude). The part I do by hand goes into [`my-analysis/`](my-analysis): SQL
answers checked by `check.py`, notes on what caused the big price jumps, and a Power BI report.

**My part is in progress:** 0 of 5 SQL answers so far, notes and report to follow.

Data: Izmir Metropolitan Municipality Open Data Portal, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
