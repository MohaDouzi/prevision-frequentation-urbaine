#!/usr/bin/env python3
"""Materialize the SQL audit table from the normalized published extract."""

from pathlib import Path
import sqlite3
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from freq_urb.config import DATA_PROCESSED  # noqa: E402


if __name__ == "__main__":
    csv_path = DATA_PROCESSED / "modeling_table.csv.gz"
    sqlite_path = DATA_PROCESSED / "freq_urb.sqlite"
    frame = pd.read_csv(csv_path, compression="infer")
    with sqlite3.connect(sqlite_path) as connection:
        frame.to_sql("source_observations", connection, if_exists="replace", index=False)
        query = (ROOT / "sql" / "build_features.sql").read_text(encoding="utf-8")
        connection.executescript(query)
        check = connection.execute("SELECT COUNT(*) FROM hourly_observations").fetchone()[0]
        connection.execute("SELECT COUNT(*) FROM hourly_observations WHERE count_bikes_per_hour < 0")
    print(f"SQL hourly_observations rows: {check}")
