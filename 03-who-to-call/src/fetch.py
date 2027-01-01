"""Download Online Retail II from the UCI repository and store its two sheets as Parquet, line by line, nothing left out.

    python src/fetch.py
"""
from __future__ import annotations

import hashlib
import io
import json
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
LINES = ROOT / "data" / "lines"
SOURCE = ROOT / "data" / "source.json"
URL = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"
FILES = {"Year 2009-2010": "sheet_1", "Year 2010-2011": "sheet_2"}


def tidy(sheet: pd.DataFrame, number: int) -> pd.DataFrame:
    """Give every column one type. Values are not changed: cleaning happens in SQL, where it can be read and tested."""
    def text(column: pd.Series) -> pd.Series:
        return column.map(lambda v: None if pd.isna(v) else str(v)).astype("string")

    return pd.DataFrame({
        "sheet": pd.Series(number, index=sheet.index, dtype="int8"),
        "excel_row": pd.Series(range(2, len(sheet) + 2), index=sheet.index, dtype="int32"),
        "invoice": text(sheet["Invoice"]),
        "stock_code": text(sheet["StockCode"]),
        "description": text(sheet["Description"]),
        "quantity": sheet["Quantity"].astype("int32"),
        "invoiced_at": pd.to_datetime(sheet["InvoiceDate"]).astype("datetime64[s]"),
        "price": sheet["Price"].astype("float64"),
        "customer_id": pd.to_numeric(sheet["Customer ID"]).astype("Int32"),
        "country": text(sheet["Country"]),
    })


def main() -> None:
    with urllib.request.urlopen(URL, timeout=300) as resp:
        packed = resp.read()
    with zipfile.ZipFile(io.BytesIO(packed)) as z:
        workbook = z.read("online_retail_II.xlsx")
    LINES.mkdir(parents=True, exist_ok=True)
    source = {"url": URL, "doi": "10.24432/C5CG6D", "licence": "CC BY 4.0", "workbook_bytes": len(workbook),
              "workbook_sha256": hashlib.sha256(workbook).hexdigest(), "rows": {}}
    for number, (name, file) in enumerate(FILES.items(), 1):
        sheet = pd.read_excel(io.BytesIO(workbook), sheet_name=name, engine="calamine", dtype=object)
        tidy(sheet, number).to_parquet(LINES / f"{file}.parquet", index=False, compression="zstd", compression_level=19)
        source["rows"][file] = len(sheet)
        print(f"{name}: {len(sheet):,} lines")
    SOURCE.write_text(json.dumps(source, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
