"""Download daily wholesale produce bulletins from the Izmir Metropolitan Municipality open API.

The API answers one day per request and returns 204 for days without a bulletin.
Every answered day (including the empty ones) is appended to data/raw/<year>.jsonl,
so an interrupted run continues where it stopped and a weekly refresh asks only for new days.

    python src/fetch.py 2015-01-01            # until yesterday
    python src/fetch.py 2026-12-01 2026-12-25
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

API = "https://openapi.izmir.bel.tr/api/ibb/halfiyatlari/sebzemeyve/{day}"
RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
WORKERS = 3          # a public city API: stay polite
KEEP = ("MalId", "MalAdi", "MalTipAdi", "Birim", "AsgariUcret", "OrtalamaUcret", "AzamiUcret")


def business_days(start: dt.date, end: dt.date) -> list[dt.date]:
    """Weekdays only: the market publishes no weekend bulletin."""
    n = (end - start).days + 1
    return [d for d in (start + dt.timedelta(i) for i in range(n)) if d.weekday() < 5]


def known_days(raw: Path = RAW) -> set[str]:
    days: set[str] = set()
    for file in raw.glob("*.jsonl"):
        with file.open(encoding="utf-8") as fh:
            days.update(json.loads(line)["day"] for line in fh if line.strip())
    return days


def get_day(day: dt.date, tries: int = 4) -> dict | None:
    """Return {"day", "rows"}; rows is empty when there was no bulletin. None = could not be read."""
    req = urllib.request.Request(API.format(day=day), headers={"User-Agent": "produce-price-portfolio/1.0"})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=40) as resp:
                body = resp.read()
            items = json.loads(body)["HalFiyatListesi"] if body else []
            return {"day": day.isoformat(), "rows": [[row.get(k) for k in KEEP] for row in items]}
        except urllib.error.HTTPError as err:
            if err.code in (404, 400):
                return {"day": day.isoformat(), "rows": []}
            time.sleep(5 * (attempt + 1))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError):
            time.sleep(5 * (attempt + 1))
    return None


def main(start: dt.date, end: dt.date) -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    have = known_days()
    todo = [d for d in business_days(start, end) if d.isoformat() not in have]
    print(f"{len(todo)} days to download ({len(have)} already here)", flush=True)
    failed = 0
    with ThreadPoolExecutor(WORKERS) as pool:
        for i, res in enumerate(pool.map(get_day, todo), 1):
            if res is None:
                failed += 1
                continue
            with (RAW / f"{res['day'][:4]}.jsonl").open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(res, ensure_ascii=False) + "\n")
            if i % 250 == 0:
                print(f"{i}/{len(todo)} {res['day']}", flush=True)
    print(f"done, {failed} failed", flush=True)


if __name__ == "__main__":
    first = dt.date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else dt.date(2015, 1, 1)
    last = dt.date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else dt.date.today() - dt.timedelta(1)
    main(first, last)
