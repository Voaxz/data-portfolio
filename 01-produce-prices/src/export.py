"""Everything people open: the weekly Excel report (TR + EN), the data behind docs/index.html, CSVs for Power BI.

    python src/export.py
"""
from __future__ import annotations

import json
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import ColorScaleRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "prices.duckdb"

TEXT = {
    "en": dict(
        week="This week", offer="Offer check", cal="Buying calendar", about="About",
        title="Wholesale produce prices, week of {d}", unit_note="TL per unit, Izmir wholesale market",
        cols=["Product", "Unit", "Low", "Middle", "High", "Last week", "Change", "Year ago", "On the year",
              "In 4 weeks", "Likely from", "Likely to"],
        units={"kg": "kg", "piece": "piece", "bunch": "bunch"},
        offer_rows=["Product", "Offered price (TL)", "Quantity", "Lowest quote this week", "Highest quote this week",
                    "Middle", "Offer against the middle", "Difference on this order (TL)", "Verdict"],
        verdict=("Below this week's range: ask about quality and weight", "Lower half of this week's range",
                 "Upper half of this week's range", "Above this week's range"),
        legend="Yellow cells are yours to fill in; the rest is calculated.",
        months=["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
        cal_note="Usual price against the product's own yearly average. Green: cheap for this product. Purple: dear.",
        about_rows=[
            "Source: Izmir Metropolitan Municipality Open Data, wholesale market bulletins (CC BY 4.0).",
            "Low and high are quoted prices. The bulletin's own 'average' is the middle of the two, not a traded average.",
            "Weekly price = median of the week's bulletins. Wrong bulletins are excluded and kept in excluded_price.",
            "'In 4 weeks' comes from a model tested year by year on 2019-2026: average error {e:.0%}, against {n:.0%} if you assume no change.",
            "'Likely from / to' held the real price in {c:.0%} of past cases (target 80%).",
        ]),
    "tr": dict(
        week="Bu hafta", offer="Teklif kontrol", cal="Alım takvimi", about="Açıklama",
        title="Hal fiyatları, {d} haftası", unit_note="Birim başına TL, İzmir sebze meyve hali",
        cols=["Ürün", "Birim", "En düşük", "Orta", "En yüksek", "Geçen hafta", "Değişim", "Geçen yıl", "Yıllık değişim",
              "4 hafta sonra", "Olası alt", "Olası üst"],
        units={"kg": "kg", "piece": "adet", "bunch": "bağ"},
        offer_rows=["Ürün", "Teklif edilen fiyat (TL)", "Miktar", "Bu hafta en düşük", "Bu hafta en yüksek",
                    "Orta", "Teklifin ortaya farkı", "Bu siparişteki fark (TL)", "Sonuç"],
        verdict=("Bu haftanın aralığının altında: kaliteyi ve gramajı sor", "Bu haftanın aralığının alt yarısında",
                 "Bu haftanın aralığının üst yarısında", "Bu haftanın aralığının üstünde"),
        legend="Sarı hücreleri sen doldur; gerisi hesaplanır.",
        months=["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"],
        cal_note="Ürünün kendi yıllık ortalamasına göre olağan fiyatı. Yeşil: bu ürün için ucuz. Mor: pahalı.",
        about_rows=[
            "Kaynak: İzmir Büyükşehir Belediyesi Açık Veri Portalı, hal fiyat bültenleri (CC BY 4.0).",
            "En düşük ve en yüksek, ilan edilen fiyattır. Bültendeki 'ortalama' ikisinin ortasıdır, satış ortalaması değildir.",
            "Haftalık fiyat = haftanın bültenlerinin ortancası. Hatalı bültenler hesaba girmez, excluded_price tablosunda durur.",
            "'4 hafta sonra' 2019-2026 arasında yıl yıl sınanmış bir modelden gelir: ortalama hata %{e100:.0f}; fiyat değişmez denirse %{n100:.0f}.",
            "'Olası alt / üst' aralığı geçmişte gerçek fiyatı %{c100:.0f} oranında içerdi (hedef %80).",
        ]),
}
FONT = "Arial"
HEAD = PatternFill("solid", fgColor="2B1338")
INPUT = PatternFill("solid", fgColor="FFFF00")
LINE = Border(bottom=Side(style="hair", color="B9B2BD"))


def alphabet(name: str) -> str:
    """Sort key that puts Turkish letters where a Turkish reader expects them."""
    order = "aâbcçdefgğhıiîjklmnoöpqrsştuüvwxyz"
    low = name.replace("I", "ı").replace("İ", "i").lower()
    return "".join(chr(97 + order.index(ch)) if ch in order else ch for ch in low)


def monthly_calendar(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Season profile per month, as a share above or below the product's own year."""
    s = con.execute("select s.product_id, s.iso_week, s.season from mart_season s join v_calendar using (product_id)").df()
    s["month"] = (pd.Timestamp("2026-01-01") + pd.to_timedelta((s["iso_week"].clip(upper=52) - 1) * 7, unit="D")).dt.month
    return np.exp(s.groupby(["product_id", "month"])["season"].mean().unstack()) - 1


def head(ws, row: int, labels: list[str]) -> None:
    for j, label in enumerate(labels, 1):
        c = ws.cell(row, j, label)
        c.font, c.fill = Font(name=FONT, bold=True, color="FFFFFF"), HEAD
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="left" if j == 1 else "center")
    ws.row_dimensions[row].height = 32


def workbook(con: duckdb.DuckDBPyConnection, lang: str, path: Path) -> None:
    t = TEXT[lang]
    name = "name_" + lang
    rows = con.execute(f"""
        select v.product_id, v.{name} as name, v.unit, v.low, v.price, v.high, m.prev_price, v.price_year_ago,
               f.price as f4, f.lo, f.hi
        from v_today v
        join mart_weekly m on m.product_id = v.product_id and m.week = (select max(week) from mart_weekly)
        left join forecast f on f.product_id = v.product_id and f.weeks_ahead = 4
        """).df().sort_values("name", key=lambda s: s.map(alphabet)).reset_index(drop=True)
    last = con.execute("select max(day) from fact_price").fetchone()[0]
    sc = con.execute("select model, no_change, interval_coverage from model_scores where weeks_ahead = 4").fetchone()
    wb = Workbook()

    ws = wb.active
    ws.title = t["week"]
    ws["A1"], ws["A2"] = t["title"].format(d=last.strftime("%d.%m.%Y")), t["unit_note"]
    ws["A1"].font, ws["A2"].font = Font(name=FONT, bold=True, size=14), Font(name=FONT, color="6B6470")
    head(ws, 4, t["cols"])
    for i, r in enumerate(rows.itertuples(), 5):
        values = [r.name, t["units"][r.unit], r.low, r.price, r.high, r.prev_price, f'=IF(F{i}="","",D{i}/F{i}-1)',
                  r.price_year_ago, f'=IF(H{i}="","",D{i}/H{i}-1)', r.f4, r.lo, r.hi]
        for j, v in enumerate(values, 1):
            c = ws.cell(i, j, None if isinstance(v, float) and np.isnan(v) else v)
            c.font, c.border = Font(name=FONT), LINE
            c.number_format = "0%" if j in (7, 9) else "#,##0.0" if j > 2 else "General"
            if j == 2:
                c.alignment = Alignment(horizontal="center")
    end = 4 + len(rows)
    warn, good = Font(name=FONT, color="7B2D8E", bold=True), Font(name=FONT, color="14713D", bold=True)
    for col in ("G", "I"):
        ws.conditional_formatting.add(f"{col}5:{col}{end}", FormulaRule(formula=[f'AND(ISNUMBER({col}5),{col}5>=0.2)'], font=warn))
        ws.conditional_formatting.add(f"{col}5:{col}{end}", FormulaRule(formula=[f'AND(ISNUMBER({col}5),{col}5<=-0.2)'], font=good))
    ws.freeze_panes, ws.auto_filter.ref = "B5", f"A4:L{end}"
    ws.column_dimensions["A"].width = 26
    for j in range(2, 13):
        ws.column_dimensions[get_column_letter(j)].width = 11.5

    wo = wb.create_sheet(t["offer"])
    wo["A1"], wo["A2"] = t["offer"], t["legend"]
    wo["A1"].font, wo["A2"].font = Font(name=FONT, bold=True, size=14), Font(name=FONT, color="6B6470")
    src = f"'{t['week']}'"
    example = rows.iloc[0]

    def look(col: str) -> str:
        return f"=INDEX({src}!${col}$5:${col}${end},MATCH($B$4,{src}!$A$5:$A${end},0))"

    lo, mid_lo, mid_hi, hi = t["verdict"]
    formulas = [example["name"], round(float(example["high"]) * 1.05, 1), 100, look("C"), look("E"), look("D"),
                "=IF(B5=\"\",\"\",B5/B9-1)", "=IF(B5=\"\",\"\",(B5-B9)*B6)",
                f'=IF(B5="","",IF(B5<B7,"{lo}",IF(B5<=B9,"{mid_lo}",IF(B5<=B8,"{mid_hi}","{hi}"))))']
    for i, (label, v) in enumerate(zip(t["offer_rows"], formulas), 4):
        a, b = wo.cell(i, 1, label), wo.cell(i, 2, v)
        a.font, b.font, a.border, b.border = Font(name=FONT), Font(name=FONT, bold=i == 12), LINE, LINE
        b.alignment = Alignment(horizontal="left")
        b.number_format = {10: "0%", 11: "#,##0"}.get(i, "#,##0.0" if i > 4 else "General")
        if i <= 6:
            b.fill, b.font = INPUT, Font(name=FONT, color="0000FF")
    dv = DataValidation(type="list", formula1=f"={src}!$A$5:$A${end}", allow_blank=False)
    wo.add_data_validation(dv)
    dv.add("B4")
    wo.column_dimensions["A"].width, wo.column_dimensions["B"].width = 34, 52

    wc = wb.create_sheet(t["cal"])
    wc["A1"], wc["A2"] = t["cal"], t["cal_note"]
    wc["A1"].font, wc["A2"].font = Font(name=FONT, bold=True, size=14), Font(name=FONT, color="6B6470")
    head(wc, 4, [t["cols"][0], *t["months"]])
    cal = monthly_calendar(con)
    names = con.execute(f"select product_id, {name} as name from dim_product").df().set_index("product_id")["name"]
    cal = cal.assign(name=names).sort_values("name", key=lambda s: s.map(alphabet)).set_index("name")
    for i, (product, row) in enumerate(cal.iterrows(), 5):
        wc.cell(i, 1, product).font = Font(name=FONT)
        for j, v in enumerate(row, 2):
            c = wc.cell(i, j, round(float(v), 3) if np.isfinite(v) else None)
            c.number_format, c.font, c.alignment = "+0%;-0%;0%", Font(name=FONT, size=9), Alignment(horizontal="center")
    wc.conditional_formatting.add(
        f"B5:M{4 + len(cal)}",
        ColorScaleRule(start_type="num", start_value=-0.45, start_color="5AAE61", mid_type="num", mid_value=0,
                       mid_color="F7F7F7", end_type="num", end_value=0.8, end_color="9970AB"))
    wc.freeze_panes = "B5"
    wc.column_dimensions["A"].width = 26

    wa = wb.create_sheet(t["about"])
    for i, line in enumerate(t["about_rows"], 1):
        c = wa.cell(i, 1, line.format(e=sc[0], n=sc[1], c=sc[2], e100=100 * sc[0], n100=100 * sc[1], c100=100 * sc[2]))
        c.font, c.alignment = Font(name=FONT), Alignment(wrap_text=True, vertical="top")
    wa.column_dimensions["A"].width = 110
    wb.save(path)


def page_data(con: duckdb.DuckDBPyConnection, path: Path) -> None:
    """One JSON record per line: first the page totals, then one record per product."""
    weeks = pd.date_range(*con.execute("select min(week), max(week) from mart_weekly").fetchone(), freq="7D")
    pos = {w: i for i, w in enumerate(weeks)}
    m = con.execute("select week, product_id, price, low, high from mart_weekly").df()
    m["i"] = pd.to_datetime(m["week"]).map(pos)
    fc = con.execute("select * from forecast").df()
    season = con.execute("select product_id, iso_week, season from mart_season where iso_week <= 52").df()
    cal = con.execute("select * from v_calendar").df().set_index("product_id")
    today = con.execute("select * from v_today").df().set_index("product_id")
    scores = con.execute("select * from model_scores order by weeks_ahead").df()
    rule = con.execute("""select 1 - sum(decisions * (1 - saving_rule)) / sum(decisions) as rule,
        1 - sum(decisions * (1 - saving_always_4)) / sum(decisions) as always4,
        1 - sum(decisions * (1 - saving_perfect)) / sum(decisions) as perfect, count(*) as products from buying_rule""").df().iloc[0]
    spread = con.execute("select high_over_low from v_spread order by year desc limit 1").fetchone()[0]
    movers = con.execute("select name_tr, name_en, prev_price, price, wow, unusual from v_movers order by abs(wow) desc limit 10").df()
    first = {
        "start": str(weeks[0].date()), "weeks": len(weeks),
        "last_day": str(con.execute("select max(day) from fact_price").fetchone()[0]),
        "days": con.execute("select count(distinct day) from fact_price").fetchone()[0],
        "prices": con.execute("select count(*) from fact_price").fetchone()[0],
        "season_median": round(float(cal["dearest_over_cheapest"].median()), 3),
        "season_over3": int((cal["dearest_over_cheapest"] >= 3).sum()), "season_n": len(cal),
        "spread": round(float(spread), 3), "rule": {k: round(float(v), 4) for k, v in rule.items()},
        "scores": json.loads(scores.round(4).to_json(orient="records")),
        "movers": json.loads(movers.round(4).to_json(orient="records", force_ascii=False)),
    }
    lines = [json.dumps(first, ensure_ascii=False)]
    for pid in cal.index:
        g = m[m["product_id"] == pid].sort_values("i")
        price = [None] * len(weeks)
        for i, p in zip(g["i"], g["price"]):
            price[int(i)] = round(float(p), 2)
        s = season[season["product_id"] == pid].set_index("iso_week")["season"].reindex(range(1, 53))
        rec = {"id": int(pid), "tr": cal.at[pid, "name_tr"], "en": cal.at[pid, "name_en"], "grp": cal.at[pid, "grp"],
               "cheap": int(cal.at[pid, "cheapest_week"]), "dear": int(cal.at[pid, "dearest_week"]),
               "ratio": round(float(cal.at[pid, "dearest_over_cheapest"]), 2),
               "season": [None if pd.isna(v) else round(float(v), 3) for v in s], "p": price}
        if pid in today.index:
            r = today.loc[pid]
            rec["now"] = {"lo": float(r["low"]), "mid": float(r["price"]), "hi": float(r["high"]), "unit": r["unit"],
                          "yoy": None if pd.isna(r["yoy"]) else round(float(r["yoy"]), 3)}
            f = fc[fc["product_id"] == pid].sort_values("weeks_ahead")
            rec["f"] = [[int(a), round(float(b), 1), round(float(c), 1), round(float(d), 1)]
                        for a, b, c, d in f[["weeks_ahead", "price", "lo", "hi"]].itertuples(index=False)]
        lines.append(json.dumps(rec, ensure_ascii=False))
    path.write_text("[\n" + ",\n".join(lines) + "\n]\n", encoding="utf-8")


def power_bi(con: duckdb.DuckDBPyConnection, folder: Path) -> None:
    """Star schema for the Power BI report: one fact, two dimensions, UTF-8 with BOM so Turkish letters survive."""
    folder.mkdir(parents=True, exist_ok=True)
    queries = {
        "fact_weekly_price": "select week, product_id, price, low, high from mart_weekly where week >= '2019-01-01' order by week, product_id",
        "dim_product": "select product_id, name_tr, name_en, grp as product_group, unit, storable from dim_product order by product_id",
        "dim_week": """select distinct week, year(week) as year, month(week) as month, weekofyear(week) as iso_week
                       from mart_weekly where week >= '2019-01-01' order by week""",
    }
    for name, sql in queries.items():
        con.execute(sql).df().to_csv(folder / f"{name}.csv", index=False, encoding="utf-8-sig")


PICTURE = ["Strawberry", "Courgette", "Cucumber", "Aubergine (long)", "Pepper (Sivri)", "Watermelon", "Tomato", "Melon", "Onion (dry)",
           "Potato", "Apple (Golden)", "Broccoli", "Carrot", "Spinach", "Orange", "Lemon"]


def calendar_picture(con: duckdb.DuckDBPyConnection, path: Path) -> None:
    """The buying calendar as a still picture for the README."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap

    s = con.execute("select name_en, iso_week, season from mart_season join dim_product using (product_id) where iso_week <= 52").df()
    grid = s[s["name_en"].isin(PICTURE)].pivot(index="name_en", columns="iso_week", values="season")
    grid = grid.loc[grid.idxmin(axis=1).sort_values().index]
    fig, ax = plt.subplots(figsize=(10, 4.6), dpi=150)
    ax.imshow(np.exp(grid) - 1, aspect="auto", vmin=-0.8, vmax=0.8, interpolation="nearest",
              cmap=LinearSegmentedColormap.from_list("calendar", ["#1b7837", "#f1edf3", "#762a83"]))
    ax.set_yticks(range(len(grid)), grid.index, fontsize=10)
    ax.set_xticks([52 / 12 * (m + 0.5) - 0.5 for m in range(12)], TEXT["en"]["months"], fontsize=10)
    ax.set_yticks(np.arange(len(grid) + 1) - 0.5, minor=True)
    ax.grid(which="minor", axis="y", color="white", linewidth=2)
    ax.tick_params(which="both", length=0)
    ax.spines[:].set_visible(False)
    fig.text(0.01, 0.955, "When each product is cheap", fontsize=14, fontweight="bold", color="#2b1338")
    fig.text(0.99, 0.958, "green: cheap for this product    purple: dear    inflation removed", ha="right", fontsize=9.5, color="#6a5a73")
    fig.subplots_adjust(left=0.15, right=0.99, top=0.92, bottom=0.07)
    fig.savefig(path)
    plt.close(fig)


def results(con: duckdb.DuckDBPyConnection, page: Path, path: Path) -> None:
    """The headline numbers in one small file; tests compare the README with it."""
    totals = json.loads(page.read_text(encoding="utf-8").splitlines()[1].rstrip(","))
    keep = {k: totals[k] for k in ("last_day", "days", "prices", "season_median", "season_over3", "season_n", "spread", "rule")}
    keep["scores"] = {str(s["weeks_ahead"]): {k: s[k] for k in ("no_change", "model", "gain_vs_no_change", "interval_coverage")}
                      for s in totals["scores"]}
    keep["build_log"] = dict(con.execute("select step, n from build_log").fetchall())
    path.write_text(json.dumps(keep, indent=1) + "\n", encoding="utf-8")


def main() -> None:
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "docs").mkdir(exist_ok=True)
    with duckdb.connect(str(DB), read_only=True) as con:
        for lang in ("en", "tr"):
            workbook(con, lang, ROOT / "reports" / f"weekly_report_{lang}.xlsx")
        page_data(con, ROOT / "docs" / "data.json")
        power_bi(con, ROOT / "data" / "powerbi")
        calendar_picture(con, ROOT / "reports" / "calendar.png")
        results(con, ROOT / "docs" / "data.json", ROOT / "reports" / "results.json")


if __name__ == "__main__":
    main()
