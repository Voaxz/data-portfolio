"""What the product team uses: page data, main figure and an Excel test planner. Reads reports/results.json and the database.

    python src/export.py
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from statistics import NormalDist

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from openpyxl import Workbook  # noqa: E402
from openpyxl.formatting.rule import FormulaRule  # noqa: E402
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side  # noqa: E402
from openpyxl.worksheet.datavalidation import DataValidation  # noqa: E402

from analyse import DB, EASIER, MONTH, OUT, ROOT, WORTH_IT  # noqa: E402

FONT = "Arial"
HEAD, INPUT = PatternFill("solid", fgColor="1A1A19"), PatternFill("solid", fgColor="FFF7B0")
LINE = Border(bottom=Side(style="thin", color="DDDDDD"))
INK, SOFT, BLUE, GREY = "#1a1a19", "#5f5f5b", "#257de0", "#b9b9b3"


def group_size(p1: float, change: float, power: float = 0.8, alpha: float = 0.05) -> float:
    """Players per group to find p1 -> p1 + change. The formula of power.prop.test in R."""
    z = NormalDist().inv_cdf
    p2 = p1 + change
    mean = (p1 + p2) / 2
    need = z(1 - alpha / 2) * math.sqrt(2 * mean * (1 - mean)) + z(power) * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))
    return (need / change) ** 2


def page_data(r: dict) -> dict:
    """The numbers of the page, in players per 1,000 matches made 10 points easier where that is the scale."""
    def per_1000(e: dict) -> dict:
        return {k: round(10 * e[k], 2) for k in ("value", "low", "high")}

    return {"plays": r["plays"], "players": r["players"], "rates": r["rates"], "dashboard": r["dashboard"], "worth_it": 10 * WORTH_IT,
            "experiment": per_1000(r["easier_match"]), "opponent": per_1000(r["opponent_100_stronger"]["easier"]),
            "implied": round(10 * EASIER * r["predicted_by_dashboard"] / r["effect"]["win"]["value"], 2),
            "colour_step": r["effect"]["win"]["value"], "hidden": r["hidden_black_leavers"], "false_alarms": r["false_alarms"]}


def figure(d: dict, path: Path) -> None:
    plt.rcParams.update({"font.family": ["Liberation Sans", "DejaVu Sans"], "font.size": 11, "text.color": INK})
    fig, (a, b) = plt.subplots(1, 2, figsize=(12, 5.2), dpi=160, gridspec_kw={"width_ratios": [1, 1.25], "wspace": 0.1})
    fig.subplots_adjust(left=0.02, right=0.98, top=0.74, bottom=0.17)
    fig.text(0.02, 0.93, "The easier side wins more often, but plays again just as often.", fontsize=17, fontweight="bold")
    fig.text(0.02, 0.87, f"{d['plays'] / 1e6:.1f} million player-games on Lichess, 1 to 4 November 2019. The server draws the colour; "
             "White is the easier side.", color=SOFT)

    rows = [("Wins the game", "win"), ("Plays again within an hour", "again")]
    for i, (label, key) in enumerate(rows):
        y = -i * 3.2
        a.text(0, y + 0.75, label, fontweight="bold", va="bottom")
        for j, (side, color) in enumerate((("white", BLUE), ("black", GREY))):
            v = d["rates"][f"{key}_{side}"]
            a.barh(y - j * 0.95, v, height=0.8, color=color)
            a.text(1.5, y - j * 0.95, side.capitalize(), va="center", color="white" if side == "white" else INK)
            a.text(v + 1, y - j * 0.95, f"{v:.1f}%", va="center")
    a.set_xlim(0, 100)
    a.set_ylim(-4.7, 1.45)
    a.axis("off")

    b.set_title("Extra returns per 1,000 matches made 10 points easier to win", fontsize=11, fontweight="bold", loc="left", x=0.0)
    b.axvline(0, color=GREY, lw=1)
    b.axvline(d["worth_it"], color=SOFT, lw=1.5, dashes=(6, 4))
    b.text(d["worth_it"] - 0.2, 2.62, f"worth the work: {d['worth_it']:.0f}\n(an assumption)", color=SOFT, ha="right", va="top")
    items = [("What the win and loss dashboard implies", {"value": d["implied"]}, GREY),
             ("The experiment: colour drawn by the server", d["experiment"], BLUE),
             ("Weaker opponents (not random, adjusted)", d["opponent"], GREY)]
    for y, (label, e, color) in zip((2, 1, 0), items):
        if "low" in e:
            b.plot([e["low"], e["high"]], [y, y], color=color, lw=3, solid_capstyle="round")
        b.plot(e["value"], y, "o", color=color, ms=11, mec="white", mew=2)
        span = f"  ({e['low']:.1f} to {e['high']:.1f})".replace("-", "\N{MINUS SIGN}") if "low" in e else ""
        b.text(0.12, y + 0.2, label, va="bottom", fontweight="bold" if color == BLUE else "normal")
        b.text(max(e.get("high", 0), e["value"]) + 0.45, y, f"{e['value']:.1f}{span}", va="center")
    b.set_xlim(-1.7, 11)
    b.set_ylim(-0.4, 2.7)
    b.set_yticks([])
    b.set_xticks(range(0, 11, 2))
    b.tick_params(length=0, colors=SOFT)
    b.spines[:].set_visible(False)
    fig.text(0.02, 0.03, "Bars: plain rates. Right: 95% intervals, clustered by player. Data: Lichess open database, CC0.", color=SOFT, fontsize=9.5)
    fig.savefig(path)
    plt.close(fig)


def put(ws, cell: str, value, bold: bool = False, fmt: str | None = None, color: str = "000000", fill: PatternFill | None = None) -> None:
    c = ws[cell]
    c.value, c.font, c.alignment = value, Font(name=FONT, bold=bold, color=color), Alignment(vertical="center", wrap_text=cell[0] == "C")
    c.border = LINE
    if fmt:
        c.number_format = fmt
    if fill:
        c.fill = fill


def sheet(ws, title: str, note: str, widths: tuple[float, ...]) -> None:
    ws["A1"], ws["A2"] = title, note
    ws["A1"].font, ws["A2"].font = Font(name=FONT, bold=True, size=14), Font(name=FONT, color="5F5F5B")
    ws.sheet_view.showGridLines = False
    for letter, width in zip("ABCDEFGHI", widths):
        ws.column_dimensions[letter].width = width


def rows_of(ws, start: int, rows: list[tuple]) -> None:
    """(label, value, number format, note, is input)"""
    for i, (label, value, fmt, note, is_input) in enumerate(rows, start):
        put(ws, f"A{i}", label)
        put(ws, f"B{i}", value, bold=not is_input, fmt=fmt, color="0000FF" if is_input else "000000", fill=INPUT if is_input else None)
        put(ws, f"C{i}", note, color="5F5F5B")


def planner(first_day: dict[str, tuple[int, int]], path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Plan"
    sheet(ws, "How many players does the test need?", "Fill in the yellow cells. The values shown are an example.", (44, 16, 70))
    rows_of(ws, 4, [
        ("Players who come back now", 0.75, "0.0%", "Example: next-day return on Lichess is about 75%", True),
        ("Smallest change worth finding (points)", 1, "0.0", "Decide this from money, before the test", True),
        ("New players per day", 20000, "#,##0", "Count each player once, on the first day", True),
        ("Share of them in the test", 1, "0%", "Both groups together", True),
        ("Chance of finding a real change", 0.8, "0%", "80% is usual, 90% is safer", True),
        ("False alarm rate", 0.05, "0%", "5% is usual", True)])
    size = ("(NORMSINV(1-{a}/2)*SQRT(2*({p}+{d}/2)*(1-{p}-{d}/2))+NORMSINV({w})*SQRT({p}*(1-{p})+({p}+{d})*(1-{p}-{d})))^2/{d}^2")
    rows_of(ws, 11, [
        ("Players per group", "=ROUNDUP(" + size.format(p="B4", d="(B5/100)", w="B8", a="B9") + ",0)", "#,##0",
         "Same formula as power.prop.test in R", False),
        ("Days to fill both groups", "=ROUNDUP(2*B11/(B6*B7),0)", "#,##0", "Then wait one more day for the last players to come back", False),
        ("Days to run", "=MAX(7,B12)", "#,##0", "At least one full week: weekdays and weekends differ", False)])
    limit = DataValidation(type="decimal", operator="between", formula1="0.001", formula2="0.999",
                           showErrorMessage=True, error="Between 0.1% and 99.9%")
    ws.add_data_validation(limit)
    for cell in ("B4", "B8", "B9"):
        limit.add(cell)

    wt = wb.create_sheet("Group sizes")
    sheet(wt, "Players per group, by rate now and smallest change", "Uses the last two yellow cells of the sheet Plan. Halving the change needs "
          "about four times the players.", (26, 13, 13, 13, 13, 13))
    changes = (0.5, 1, 2, 3, 5)
    for j, value in enumerate(("Rate now  |  change in points", *changes)):
        c = wt.cell(4, j + 1, value)
        c.font, c.fill, c.alignment = Font(name=FONT, bold=True, color="FFFFFF"), HEAD, Alignment(horizontal="center" if j else "left")
    for i, rate in enumerate((0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8), 5):
        a = wt.cell(i, 1, rate)
        a.number_format, a.font, a.border, a.alignment = "0%", Font(name=FONT, bold=True), LINE, Alignment(horizontal="left")
        for j in range(len(changes)):
            col = "BCDEF"[j]
            c = wt.cell(i, j + 2, "=ROUNDUP(" + size.format(p=f"$A{i}", d=f"({col}$4/100)", w="Plan!$B$8", a="Plan!$B$9") + ",0)")
            c.number_format, c.font, c.border = "#,##0", Font(name=FONT), LINE
    wt.freeze_panes = "B5"

    wr = wb.create_sheet("Read")
    sheet(wr, "What does the finished test say?", "Fill in the yellow cells. The example is real: players whose first game on 1 November 2019 was "
          "White (B) or Black (A).", (44, 16, 70))
    (n_a, k_a), (n_b, k_b) = first_day["black"], first_day["white"]
    rows_of(wr, 4, [
        ("Players in A (today's version)", n_a, "#,##0", "Count players, not games", True),
        ("A: came back", k_a, "#,##0", "", True),
        ("Players in B (new version)", n_b, "#,##0", "", True),
        ("B: came back", k_b, "#,##0", "", True),
        ("Planned share of players in B", 0.5, "0%", "", True),
        ("Change that pays for the work (points)", 1, "0.0", "The value fixed before the test", True)])
    rows_of(wr, 11, [
        ("Is the split fair? p-value", "=CHIDIST((B4-(B4+B6)*(1-B8))^2/((B4+B6)*(1-B8))+(B6-(B4+B6)*B8)^2/((B4+B6)*B8),1)", "0.000",
         "Below 0.001: the groups were not filled as planned. Find out why before reading on", False),
        ("Rate in A", "=B5/B4", "0.00%", "", False),
        ("Rate in B", "=B7/B6", "0.00%", "", False),
        ("B minus A (points)", "=100*(B13-B12)", "+0.00;-0.00;0.00", "", False),
        ("Lowest likely value (points)", "=B14-B17", "+0.00;-0.00;0.00", "95% interval", False),
        ("Highest likely value (points)", "=B14+B17", "+0.00;-0.00;0.00", "", False),
        ("Half width of the interval (points)", "=100*NORMSINV(0.975)*SQRT(B12*(1-B12)/B4+B13*(1-B13)/B6)", "0.00", "", False),
        ("Answer", '=IF(B11<0.001,"Do not read",IF(B15>B9,"Do it",IF(B16<B9,"Not worth it","Not settled")))', "General",
         "Do it: even the low end pays. Not worth it: even the high end does not pay", False)])
    wr.conditional_formatting.add("B11", FormulaRule(formula=["B11<0.001"], font=Font(name=FONT, bold=True, color="C00000")))
    for w in wb:
        w.page_setup.orientation, w.page_setup.fitToWidth, w.page_setup.fitToHeight = "landscape", 1, 0
        w.sheet_properties.pageSetUpPr.fitToPage = True
    wb.save(path)


def main() -> None:
    r = json.loads(OUT.read_text())
    d = page_data(r)
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "data.json").write_text(json.dumps(d, indent=1) + "\n", encoding="utf-8")
    figure(d, ROOT / "reports" / "effect.png")
    with duckdb.connect(str(DB), read_only=True) as con:
        first_day = {c: (n, k) for c, n, k in con.execute(
            "select color, count(*), sum(next_day::int)::bigint from mart_day where month = ? and day = '2019-11-01' group by color",
            [MONTH]).fetchall()}
    planner(first_day, ROOT / "reports" / "test_planner.xlsx")
    print("docs/data.json, reports/effect.png, reports/test_planner.xlsx")


if __name__ == "__main__":
    main()
