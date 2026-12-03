#!/usr/bin/env python3
"""Create the UTC-keyed, DST-audited extract used by the V2 protocol."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from freq_urb.config import DATA_PROCESSED, DATA_RAW, V2_CONFIG  # noqa: E402
from freq_urb.data import (  # noqa: E402
    download_weather_utc,
    normalize_counter_v2,
    normalize_weather_utc_v2,
    save_v2_normalized,
)


if __name__ == "__main__":
    counter_path = DATA_RAW / f"seattle_counter_{V2_CONFIG.data_start_date}_{V2_CONFIG.data_end_date}.json"
    weather_path = DATA_RAW / f"open_meteo_utc_{V2_CONFIG.data_start_date}_{V2_CONFIG.data_end_date}.json"
    output_path = DATA_PROCESSED / "v2_modeling_table.csv.gz"
    if not weather_path.exists():
        download_weather_utc(V2_CONFIG.data_start_date, V2_CONFIG.data_end_date, weather_path)
    counter = normalize_counter_v2(counter_path, V2_CONFIG.timezone)
    weather = normalize_weather_utc_v2(weather_path, V2_CONFIG.timezone)
    normalized = save_v2_normalized(counter, weather, output_path)
    print(f"rows={len(normalized)}")
    print(counter["timestamp_status"].value_counts(dropna=False).to_string())
    print(weather["timestamp_status"].value_counts(dropna=False).to_string())
