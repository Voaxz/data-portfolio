"""The SQL model, on a handful of made-up invoice lines."""
import datetime as dt

import duckdb
import numpy as np
import pandas as pd

from build import run_sql

START = dt.datetime(2009, 12, 1, 9)


def line(day: float, customer: int | None, code: str = "22222", quantity: int = 1, price: float = 10.0, invoice: str | None = None, sheet: int = 1):
    return {"day": day, "customer_id": customer, "stock_code": code, "quantity": quantity, "price": price, "invoice": invoice, "sheet": sheet}


def model(rows: list[dict]) -> duckdb.DuckDBPyConnection:
    df = pd.DataFrame(rows)
    df["invoice"] = [v or f"{'C' if q < 0 else ''}{500000 + i}" for i, (v, q) in enumerate(zip(df["invoice"], df["quantity"]))]
    df["excel_row"] = np.arange(2, len(df) + 2)
    df["invoiced_at"] = [START + dt.timedelta(days=float(d)) for d in df.pop("day")]
    df["customer_id"] = df["customer_id"].astype("Int32")
    df["description"], df["country"] = "thing", "United Kingdom"
    con = duckdb.connect()
    con.register("raw_line", df)
    run_sql(con)
    return con


END = line(700, 99)                                    # makes the made-up file as long as the real one


def reasons(con) -> dict[int, str | None]:
    return dict(con.execute("select line_id % 10000000 - 1, reason from labelled_line").fetchall())


def test_an_order_undone_on_the_same_day_never_happened():
    con = model([line(0, 1, quantity=70000), line(0.01, 1, quantity=-70000), line(5, 1), END])
    assert con.execute("select order_date, amount from fact_order where customer_id = 1").fetchall() == [(dt.date(2009, 12, 6), 10.0)]


def test_one_cancellation_undoes_one_line_only():
    got = reasons(model([line(0, 1), line(0, 1), line(0.01, 1, quantity=-1), END]))
    assert sorted(got[i] or "counted" for i in (1, 2, 3)) == ["counted", "undone on the same day", "undone on the same day"]


def test_a_later_return_lowers_sales_but_keeps_the_order():
    con = model([line(0, 1, quantity=3), line(4, 1, quantity=-1), END])
    assert con.execute("select count(*), sum(amount) from fact_order where customer_id = 1").fetchone() == (1, 30.0)
    assert con.execute("select sales_365, orders from mart_snapshot where customer_id = 1 and cutoff = '2010-03-01'").fetchone() == (20, 1)


def test_an_error_reversed_by_a_manual_line_is_undone_within_the_hour_only():
    wrong, fixed = line(0, 1, price=649.5, quantity=60), line(0.01, 1, code="M", quantity=-1, price=38970.0)
    assert reasons(model([wrong, fixed, END]))[1] == "undone on the same day"
    assert reasons(model([wrong, fixed | {"day": 0.2}, END]))[1] is None


def test_every_reason_for_leaving_a_line_out():
    both = {"invoice": "536365", "day": 365}
    got = reasons(model([line(0, 1, **{k: v for k, v in both.items() if k == "invoice"}) | both, line(365, 1, sheet=2) | both, line(1, None),
                         line(1, 1, code="post"), line(1, 1, code="m"), line(1, 1, price=0.0), line(1, 1, code="47503J "), END]))
    assert [got[i] for i in range(1, 8)] == ["second copy of an invoice", None, "no customer number", "not a product: delivery",
                                             "not a product: correction", "free of charge", None]


def test_two_invoices_on_one_day_are_one_order_and_gaps_are_by_hand():
    con = model([line(0, 1), line(0.1, 1), line(10, 1), line(40, 1), END])
    assert con.execute("select invoices, gap from fact_order where customer_id = 1 order by order_date").fetchall() == [(2, None), (1, 10), (1, 30)]
    assert con.execute("select orders, silent_for, usual_gap, longest_gap from mart_snapshot where customer_id = 1 and cutoff = '2010-03-01'"
                       ).fetchone() == (3, 50, 20, 30)


def test_the_ninety_days_start_on_the_cutoff_and_end_before_day_ninety():
    # Day 90 of the file is 1 March 2010, the first cutoff. Day 180 is the first day outside its window.
    con = model([line(0, 1), line(90, 1), line(0, 2), line(180, 2), line(0, 3), line(179, 3), END])
    got = con.execute("select customer_id, orders, went_quiet, next_orders from mart_snapshot where cutoff = '2010-03-01' order by 1").fetchall()
    assert got == [(1, 1, False, 1), (2, 1, True, 0), (3, 1, False, 1)]


def random_lines(seed: int = 3, n: int = 4000) -> list[dict]:
    rng = np.random.default_rng(seed)
    return [line(float(d), int(c), code=str(22220 + p), quantity=int(q), price=float(p + 1)) for d, c, p, q in zip(
        rng.integers(0, 700, n) + rng.integers(0, 8, n) / 24, rng.integers(1, 200, n), rng.integers(0, 5, n), rng.choice([1, 2, 5, -1], n))] + [END]


def test_what_is_known_on_a_morning_does_not_change_when_the_future_does():
    rows, cut = random_lines(), 396                    # day 396 is 1 January 2011
    assert START.date() + dt.timedelta(days=cut) == dt.date(2011, 1, 1)
    changed = [r if r["day"] < cut or r is rows[-1] else r | {"customer_id": 1 + r["customer_id"] % 150, "quantity": 9, "price": 77.0} for r in rows]
    known = """select cutoff, customer_id, orders, orders_365, first_order_date, last_order_date, silent_for, usual_gap, longest_gap, sales_365
               from mart_snapshot where cutoff <= '2011-01-01' order by 1, 2"""
    outcome = "select customer_id, next_amount from mart_snapshot where cutoff = '2011-01-01' order by 1"
    a, b = model(rows), model(changed)
    before = a.execute(known).fetchall()
    assert len(before) > 1000 and before == b.execute(known).fetchall()
    assert a.execute(outcome).fetchall() != b.execute(outcome).fetchall()      # the change did reach the outcome side
