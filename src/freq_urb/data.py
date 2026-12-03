"""Download and normalize the two public data sources used by the experiment."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
import requests

SOCRATA_URL = "https://data.seattle.gov/resource/65db-xm6k.json"
OPEN_METEO_URL = "https://archive-api.open-meteo.com/v1/archive"
LATITUDE = 47.627415
LONGITUDE = -122.32291


def _get_json(url: str, params: dict[str, Any]) -> Any:
    response = requests.get(url, params=params, timeout=120)
    response.raise_for_status()
    return response.json()


def download_counter(start_date: str, end_date: str, output_path: Path) -> pd.DataFrame:
    """Download the hourly combined counter values from the Seattle Socrata API."""

    params = {
        "$limit": 50000,
        "$where": f"date between '{start_date}T00:00:00' and '{end_date}T23:59:59'",
        "$order": "date ASC",
    }
    rows = _get_json(SOCRATA_URL, params)
    output_path.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    frame = pd.DataFrame(rows)
    if frame.empty:
        raise ValueError("The counter API returned no rows")
    frame = frame.rename(
        columns={
            "date": "timestamp_local",
            "fremont_bridge": "count_bikes_per_hour",
            "fremont_bridge_nb": "count_nb",
            "fremont_bridge_sb": "count_sb",
        }
    )
    frame["timestamp_local"] = pd.to_datetime(frame["timestamp_local"], errors="coerce")
    for column in ["count_bikes_per_hour", "count_nb", "count_sb"]:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    frame = frame.dropna(subset=["timestamp_local", "count_bikes_per_hour"])
    frame = frame.sort_values("timestamp_local").drop_duplicates("timestamp_local")
    return frame.reset_index(drop=True)


def download_weather(start_date: str, end_date: str, output_path: Path) -> pd.DataFrame:
    """Download hourly historical weather near the Fremont Bridge from Open-Meteo."""

    params = {
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
        "start_date": start_date,
        "end_date": end_date,
        "hourly": "temperature_2m,precipitation,wind_speed_10m",
        "timezone": "America/Los_Angeles",
    }
    payload = _get_json(OPEN_METEO_URL, params)
    output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    hourly = payload.get("hourly", {})
    frame = pd.DataFrame(hourly)
    if frame.empty:
        raise ValueError("The weather API returned no hourly rows")
    frame = frame.rename(
        columns={
            "time": "timestamp_local",
            "temperature_2m": "temperature_c",
            "precipitation": "precipitation_mm",
            "wind_speed_10m": "wind_speed_kmh",
        }
    )
    frame["timestamp_local"] = pd.to_datetime(frame["timestamp_local"], errors="coerce")
    return frame.sort_values("timestamp_local").reset_index(drop=True)


def save_normalized(counter: pd.DataFrame, weather: pd.DataFrame, output_path: Path) -> pd.DataFrame:
    """Join normalized sources on local hourly timestamp and save a compressed CSV."""

    frame = counter.merge(weather, on="timestamp_local", how="left", validate="one_to_one")
    frame["site"] = "Fremont Bridge combined counter"
    columns = [
        "site",
        "timestamp_local",
        "count_bikes_per_hour",
        "count_nb",
        "count_sb",
        "temperature_c",
        "precipitation_mm",
        "wind_speed_kmh",
    ]
    frame = frame[columns].sort_values("timestamp_local").reset_index(drop=True)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(output_path, index=False, compression={"method": "gzip", "mtime": 0})
    return frame


def load_normalized(path: Path) -> pd.DataFrame:
    """Read the normalized published extract."""

    frame = pd.read_csv(path, compression="infer", parse_dates=["timestamp_local"])
    return frame.sort_values("timestamp_local").reset_index(drop=True)
