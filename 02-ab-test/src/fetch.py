"""Download a fixed slice of the Lichess open database and turn it into small Parquet files, one per day.

A .zst file can be opened from its beginning, so only the first bytes of a month are needed. Names never reach
the repository: each player gets a number in order of first appearance, and links to games are not kept.

    python src/fetch.py 2019-11 2013-01
"""
from __future__ import annotations

import calendar
import hashlib
import io
import json
import re
import sys
import time
import urllib.error
import urllib.request
from array import array
from collections.abc import Iterable, Iterator
from pathlib import Path

import numpy as np
import pandas as pd
import zstandard

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
GAMES = ROOT / "data" / "games"
SOURCE = ROOT / "data" / "source.json"
URL = "https://database.lichess.org/standard/lichess_db_standard_rated_{month}.pgn.zst"

# Bytes to take, fixed in PLAN.md. None = the whole file.
SLICES = {"2013-01": None, "2019-10": 921_796_572, "2019-11": 1_250_000_000}

RESULT = {b"1-0": 2, b"1/2-1/2": 1, b"0-1": 0}      # half points of White; -1 = no result
COLUMNS = {"game_id": "i", "started": "i", "white_id": "i", "black_id": "i", "white_half_points": "b",
           "white_elo": "h", "black_elo": "h", "base": "i", "increment": "h", "plies": "h",
           "time_forfeit": "b", "tournament": "b", "bot": "b"}
COMMENT = re.compile(rb"\{[^}]*\}|\([^)]*\)")


def download(month: str) -> Path:
    """Fetch the slice; a broken download continues where it stopped."""
    RAW.mkdir(parents=True, exist_ok=True)
    path, url = RAW / URL.format(month=month).rsplit("/", 1)[1], URL.format(month=month)
    size = SLICES[month]
    if size is None:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=60) as resp:
            size = int(resp.headers["Content-Length"])
    failures = 0
    while (have := path.stat().st_size if path.exists() else 0) < size:
        req = urllib.request.Request(url, headers={"Range": f"bytes={have}-{size - 1}", "User-Agent": "ab-test-portfolio/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=60) as resp, path.open("ab") as out:
                if resp.status != 206:
                    raise RuntimeError("the server ignored the byte range")
                while block := resp.read(1 << 20):
                    out.write(block)
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            failures += 1
            if failures > 20:
                raise
            time.sleep(5)
    if path.stat().st_size != size:
        raise RuntimeError(f"{path.name}: expected {size} bytes, found {path.stat().st_size}")
    return path


def sha256(path: Path) -> str:
    with path.open("rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


def count_plies(moves: bytes) -> int:
    """Half-moves in a line of moves: every token that is not a move number or the result."""
    clocks = moves.count(b"[%clk")                    # one clock stamp per half-move
    if clocks:
        return clocks
    tokens = COMMENT.sub(b" ", moves).split()
    return sum(not t[:1].isdigit() and t != b"*" for t in tokens)


def games(lines: Iterable[bytes]) -> Iterator[tuple[dict[bytes, bytes], bytes]]:
    """Yield (headers, moves). A game cut off by the end of the slice is not yielded."""
    head: dict[bytes, bytes] = {}
    for line in lines:
        if line.startswith(b"["):
            key, _, value = line[1:].partition(b' "')
            head[key] = value.rstrip()[:-2]
        elif head and line.strip():
            if line.endswith(b"\n"):
                yield head, line
            head = {}


def parse(lines: Iterable[bytes]) -> pd.DataFrame:
    cols = {name: array(code) for name, code in COLUMNS.items()}
    add = [c.append for c in cols.values()]
    number: dict[bytes, int] = {}
    midnight: dict[bytes, int] = {}
    for i, (h, moves) in enumerate(games(lines), 1):
        day, clock = h[b"UTCDate"], h[b"UTCTime"]
        if day not in midnight:
            midnight[day] = calendar.timegm(time.strptime(day.decode(), "%Y.%m.%d"))
        base, _, inc = h[b"TimeControl"].partition(b"+")
        event = h[b"Event"]
        row = (
            i,
            midnight[day] + 3600 * int(clock[:2]) + 60 * int(clock[3:5]) + int(clock[6:8]),
            number.setdefault(h[b"White"].lower(), len(number) + 1),
            number.setdefault(h[b"Black"].lower(), len(number) + 1),
            RESULT.get(h[b"Result"], -1),
            int(h[b"WhiteElo"]) if h[b"WhiteElo"].isdigit() else -1,
            int(h[b"BlackElo"]) if h[b"BlackElo"].isdigit() else -1,
            int(base) if inc else -1,                 # "-" = correspondence, no clock
            int(inc) if inc else -1,
            count_plies(moves),
            h.get(b"Termination") == b"Time forfeit",
            b"tournament" in event or b"swiss" in event or b"simul" in event,
            h.get(b"WhiteTitle") == b"BOT" or h.get(b"BlackTitle") == b"BOT",
        )
        for put, value in zip(add, row):
            put(value)
    return pd.DataFrame({name: np.frombuffer(c, dtype=c.typecode) for name, c in cols.items()})


def write_days(df: pd.DataFrame, month: str) -> list[str]:
    folder = GAMES / month
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*.parquet"):
        old.unlink()
    flags = ["time_forfeit", "tournament", "bot"]
    df = df.astype(dict.fromkeys(flags, bool))
    parts = []
    for day, part in df.groupby(pd.to_datetime(df["started"], unit="s").dt.strftime("%Y-%m-%d")):
        part.to_parquet(folder / f"{day}.parquet", index=False, compression="zstd", compression_level=19,
                        use_dictionary=["base", "increment", "white_half_points"],
                        column_encoding={"game_id": "DELTA_BINARY_PACKED", "started": "DELTA_BINARY_PACKED"})
        parts.append(day)
    return parts


def main(months: list[str]) -> None:
    for month in months:
        path = download(month)
        with path.open("rb") as fh:
            stream = zstandard.ZstdDecompressor().stream_reader(fh, read_across_frames=True)
            df = parse(io.BufferedReader(stream, 1 << 22))
        days = write_days(df, month)
        log = json.loads(SOURCE.read_text()) if SOURCE.exists() else {}
        log[month] = {"url": URL.format(month=month), "bytes": path.stat().st_size, "sha256": sha256(path),
                      "games": len(df), "first_day": days[0], "last_day": days[-1]}
        SOURCE.write_text(json.dumps(dict(sorted(log.items())), indent=2) + "\n")
        print(f"{month}: {len(df):,} games, {days[0]} to {days[-1]}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:] or ["2013-01", "2019-11"])
