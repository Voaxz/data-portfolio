"""The stored files, the finished database and the numbers in the README. Database tests are skipped until src/build.py has run."""
import json
import re
from pathlib import Path

import duckdb
import pyarrow.parquet as pq
import pytest

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "calls.duckdb"
SOURCE = json.loads((ROOT / "data" / "source.json").read_text())


@pytest.fixture(scope="module")
def con():
    if not DB.exists():
        pytest.skip("run src/build.py first")
    with duckdb.connect(str(DB), read_only=True) as c:
        yield c


def test_the_files_hold_every_line_of_the_source():
    rows = {p.stem: pq.ParquetFile(p).metadata.num_rows for p in (ROOT / "data" / "lines").glob("*.parquet")}
    assert rows == SOURCE["rows"]
    assert sum(rows.values()) == 1_067_371                                     # the number published by UCI


def test_every_code_is_known(con):
    assert con.execute("select product_code from dim_code where kind = 'unknown'").fetchall() == []


def test_the_second_copy_is_the_same_invoices_line_by_line(con):
    both = "invoice in (select invoice from line where is_second_copy)"
    what = "invoice, invoiced_at, product_code, description, quantity, price, customer_id, country"
    for a, b in ((1, 2), (2, 1)):
        side = [f"select {what} from line where {both} and line_id // 10000000 = {s}" for s in (a, b)]
        assert con.execute(f"select count(*) from ({side[0]} except all {side[1]})").fetchone() == (0,)


def test_every_line_and_every_penny_is_accounted_for(con):
    n = {t: con.execute(f"select count(*), sum(amount) from {t}").fetchone() for t in ("line", "mart_line", "excluded_line")}
    assert n["mart_line"][0] + n["excluded_line"][0] == n["line"][0] == 1_067_371
    assert abs(n["mart_line"][1] + n["excluded_line"][1] - n["line"][1]) < 0.01
    steps, total = con.execute("select sum(amount) filter (where step <= 1), sum(amount) filter (where step = 3) from mart_bridge").fetchone()
    assert abs(steps - total) < 0.01


def test_undone_lines_come_in_pairs_that_cancel_out(con):
    lines, distinct = con.execute("select count(*), count(distinct line_id) from undone_line").fetchone()
    assert lines == distinct
    assert con.execute("""select count(*) from undone_line u join line a using (line_id) join line b on b.line_id = u.partner_id
                          where abs(a.amount + b.amount) > 0.001 or a.customer_id <> b.customer_id
                             or a.invoice_date <> b.invoice_date""").fetchone() == (0,)


def test_outcomes_of_the_three_periods_do_not_overlap_with_the_test_year(con):
    roles = dict(con.execute("select role, count(*) from dim_cutoff group by role").fetchall())
    assert roles == {"explore": 7, "train only": 2, "test": 10}
    assert con.execute("select max(cutoff + 90) <= '2010-12-01' from dim_cutoff where role = 'explore'").fetchone() == (True,)
    assert con.execute("select max(cutoff) + 90 <= (select max(invoice_date) from line) from dim_cutoff").fetchone() == (True,)


def test_readme_numbers_match_the_database(con):
    def one(sql: str):
        return con.execute(sql).fetchone()[0]

    bridge = {item: (lines, amount) for item, lines, amount in con.execute("select item, lines, amount from mart_bridge").fetchall()}
    # The usual recipe: drop invoices that start with C and lines without a customer, keep the rest.
    usual = dict(con.execute("""select customer_id, rank() over (order by sum(amount) desc) from line
                                where customer_id is not null and not is_cancellation and quantity > 0 group by customer_id""").fetchall())
    fake = dict(con.execute("select customer_id, sum(amount) from undone_line join line using (line_id) where amount > 0 group by 1").fetchall())
    moved = con.execute("""
        with m as (select *, abs(amount) as size, row_number() over (partition by amount, invoice_date order by invoiced_at) as n
                   from line where product_code = 'M' and not is_second_copy)
        select count(*), sum(a.size) from m a join m b on a.size = b.size and a.n = b.n
         and b.invoiced_at between a.invoiced_at and a.invoiced_at + interval 60 minute
        where a.amount < 0 and a.customer_id is not null and b.amount > 0 and b.customer_id is null""").fetchone()
    same, pairs = con.execute("""select count(*) filter (where quantity = before), count(before) from (
        select quantity, lag(quantity) over (partition by invoice, product_code, price order by line_id) as before
        from mart_line where not is_return)""").fetchone()
    # How often would two different products on the same invoice have the same quantity? A yardstick for the line above.
    chance = con.execute("""
        with a as (select line_id, invoice, product_code, quantity,
                          row_number() over (partition by invoice, product_code, price order by line_id) as n
                   from mart_line where not is_return)
        select avg(p) from (select avg((o.quantity = a.quantity)::int) as p
                            from a join a o on o.invoice = a.invoice and o.product_code <> a.product_code
                            where a.n = 2 group by a.line_id)""").fetchone()[0]
    first, usual_month = con.execute("""with m as (select date_trunc('month', first_order_date) as month, count(*) as n from dim_customer group by 1)
        select max(n) filter (where month = '2009-12-01'), median(n) filter (where month between '2010-06-01' and '2011-11-01') from m""").fetchone()
    back = """select 100 * avg((not went_quiet)::int) from mart_snapshot join dim_cutoff using (cutoff)
              where role = 'explore' and silent_for between 90 and 119"""
    want = {
        "lines": f"{one('select count(*) from line'):,}",
        "raw": f"{bridge['both sheets, as downloaded'][1] / 1e6:.1f}",
        "sales": f"{bridge['customer sales after returns'][1] / 1e6:.1f}",
        "customers": f"{one('select count(distinct customer_id) from fact_order'):,}",
        "orders": f"{one('select count(*) from fact_order'):,}",
        "copy_invoices": f"{one('select count(distinct invoice) from line where is_second_copy'):,}",
        "copy": f"{-bridge['second copy of an invoice'][1]:,.0f}",
        "rank_a": f"{usual[16446]}", "rank_b": f"{usual[12346]}",
        "fake_a": f"{fake[16446]:,.0f}", "fake_b": f"{fake[12346]:,.0f}",
        "undone": f"{sum(fake.values()):,.0f}",
        "moved": f"{moved[0]}", "moved_sum": f"{moved[1]:,.0f}",
        "no_customer": f"{-bridge['no customer number'][1] / 1e6:.1f}",
        "first_month": f"{first:,}", "usual_month": f"{usual_month:.0f}",
        "same": f"{100 * same / pairs:.0f}",
        "chance": f"{100 * chance:.0f}",
        "back": f"{one(back):.0f}",
    }
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert dict(re.findall(r"<!--n:(\w+)-->([+-]?[\d.,]*\d)", text)) == want
