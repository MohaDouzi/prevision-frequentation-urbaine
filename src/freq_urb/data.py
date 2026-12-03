"""Download and normalize the two public data sources used by the experiment."""

from __future__ import annotations

import json
from datetime import timezone as dt_timezone
from pathlib import Path
from typing import Any

from dateutil import tz
import numpy as np
import pandas as pd
import requests

SOCRATA_URL = "https://data.seattle.gov/resource/65db-xm6k.json"
OPEN_METEO_URL = "https://archive-api.open-meteo.com/v1/archive"
OPEN_METEO_UTC_URL = "https://archive-api.open-meteo.com/v1/archive"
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


def download_weather_utc(start_date: str, end_date: str, output_path: Path) -> pd.DataFrame:
    """Download the same archive with the API response explicitly in UTC."""

    params = {
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
        "start_date": start_date,
        "end_date": end_date,
        "hourly": "temperature_2m,precipitation,wind_speed_10m",
        "timezone": "UTC",
    }
    payload = _get_json(OPEN_METEO_UTC_URL, params)
    output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    hourly = payload.get("hourly", {})
    frame = pd.DataFrame(hourly).rename(
        columns={
            "time": "timestamp_utc",
            "temperature_2m": "temperature_c",
            "precipitation": "precipitation_mm",
            "wind_speed_10m": "wind_speed_kmh",
        }
    )
    if frame.empty:
        raise ValueError("The UTC weather API returned no hourly rows")
    frame["timestamp_utc"] = pd.to_datetime(frame["timestamp_utc"], utc=True, errors="coerce")
    return frame.sort_values("timestamp_utc").reset_index(drop=True)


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


def localize_floating_timestamps(values: pd.Series, timezone_name: str) -> pd.DataFrame:
    """Map source timestamps without offsets to UTC without guessing DST rows.

    Seattle's Socrata column is a floating timestamp: it describes the clock
    time of detection but does not carry an offset. A spring-forward timestamp
    does not exist, and a fall-back timestamp is ambiguous. Both are retained
    with an explicit status and a missing UTC instant; neither is silently
    shifted or merged with another hour.
    """

    zone = tz.gettz(timezone_name)
    naive_values = pd.to_datetime(values, errors="coerce")
    local_values: list[Any] = []
    utc_values: list[Any] = []
    statuses: list[str] = []
    for value in naive_values:
        if pd.isna(value):
            local_values.append(pd.NaT)
            utc_values.append(pd.NaT)
            statuses.append("invalid_timestamp")
            continue
        naive_dt = value.to_pydatetime()
        aware_local = naive_dt.replace(tzinfo=zone)
        if not tz.datetime_exists(aware_local):
            local_values.append(pd.NaT)
            utc_values.append(pd.NaT)
            statuses.append("nonexistent_local_time")
        elif tz.datetime_ambiguous(aware_local):
            local_values.append(pd.NaT)
            utc_values.append(pd.NaT)
            statuses.append("ambiguous_local_time")
        else:
            local_values.append(pd.Timestamp(aware_local))
            utc_values.append(pd.Timestamp(aware_local.astimezone(dt_timezone.utc)))
            statuses.append("valid")
    return pd.DataFrame(
        {
            "timestamp_local": pd.Series(local_values, dtype=f"datetime64[ns, {timezone_name}]"),
            "timestamp_utc": pd.Series(utc_values, dtype="datetime64[ns, UTC]"),
            "timestamp_status": statuses,
        }
    )


def normalize_counter_v2(raw_path: Path, timezone_name: str) -> pd.DataFrame:
    """Normalize the counter while retaining DST and source-time metadata."""

    rows = json.loads(raw_path.read_text(encoding="utf-8"))
    frame = pd.DataFrame(rows).rename(
        columns={
            "date": "timestamp_local_floating",
            "fremont_bridge": "count_bikes_per_hour",
            "fremont_bridge_nb": "count_nb",
            "fremont_bridge_sb": "count_sb",
        }
    )
    frame["timestamp_local_floating"] = pd.to_datetime(
        frame["timestamp_local_floating"], errors="coerce"
    )
    for column in ["count_bikes_per_hour", "count_nb", "count_sb"]:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    localized = localize_floating_timestamps(frame["timestamp_local_floating"], timezone_name)
    frame = pd.concat([frame.reset_index(drop=True), localized], axis=1)
    frame["measurement_end_utc"] = frame["timestamp_utc"] + pd.Timedelta(hours=1)
    frame["site"] = "Fremont Bridge combined counter"
    return frame.sort_values("timestamp_local_floating").reset_index(drop=True)


def normalize_weather_v2(raw_path: Path, timezone_name: str) -> pd.DataFrame:
    """Normalize weather valid times to UTC; no forecast-origin claim is made."""

    payload = json.loads(raw_path.read_text(encoding="utf-8"))
    hourly = payload.get("hourly", {})
    frame = pd.DataFrame(hourly).rename(
        columns={
            "time": "timestamp_local_floating",
            "temperature_2m": "temperature_c",
            "precipitation": "precipitation_mm",
            "wind_speed_10m": "wind_speed_kmh",
        }
    )
    frame["timestamp_local_floating"] = pd.to_datetime(
        frame["timestamp_local_floating"], errors="coerce"
    )
    localized = localize_floating_timestamps(frame["timestamp_local_floating"], timezone_name)
    frame = pd.concat([frame.reset_index(drop=True), localized], axis=1)
    return frame.sort_values("timestamp_local_floating").reset_index(drop=True)


def normalize_weather_utc_v2(raw_path: Path, timezone_name: str) -> pd.DataFrame:
    """Normalize a weather response requested with ``timezone=UTC``."""

    payload = json.loads(raw_path.read_text(encoding="utf-8"))
    if payload.get("timezone") != "GMT" or payload.get("utc_offset_seconds") != 0:
        raise ValueError("Expected an Open-Meteo response explicitly expressed in UTC")
    hourly = payload.get("hourly", {})
    frame = pd.DataFrame(hourly).rename(
        columns={
            "time": "timestamp_utc",
            "temperature_2m": "temperature_c",
            "precipitation": "precipitation_mm",
            "wind_speed_10m": "wind_speed_kmh",
        }
    )
    frame["timestamp_utc"] = pd.to_datetime(frame["timestamp_utc"], utc=True, errors="coerce")
    frame["timestamp_local"] = frame["timestamp_utc"].dt.tz_convert(timezone_name)
    frame["timestamp_local_floating"] = frame["timestamp_local"].dt.tz_localize(None)
    frame["timestamp_status"] = np.where(frame["timestamp_utc"].notna(), "valid", "invalid_timestamp")
    return frame.sort_values("timestamp_utc").reset_index(drop=True)


def save_v2_normalized(
    counter: pd.DataFrame, weather: pd.DataFrame, output_path: Path
) -> pd.DataFrame:
    """Join counter and weather on valid UTC instants, retaining counter rows."""

    weather_valid = weather.loc[weather["timestamp_status"].eq("valid")].copy()
    weather_valid = weather_valid[
        ["timestamp_utc", "temperature_c", "precipitation_mm", "wind_speed_kmh"]
    ]
    counter_valid = counter.loc[counter["timestamp_status"].eq("valid")].copy()
    counter_invalid = counter.loc[~counter["timestamp_status"].eq("valid")].copy()
    frame_valid = counter_valid.merge(
        weather_valid,
        on="timestamp_utc",
        how="left",
        validate="one_to_one",
    )
    for column in ["temperature_c", "precipitation_mm", "wind_speed_kmh"]:
        counter_invalid[column] = pd.Series(
            [float("nan")] * len(counter_invalid), index=counter_invalid.index, dtype="float64"
        )
    frame = pd.concat([frame_valid, counter_invalid], ignore_index=True, sort=False)
    columns = [
        "site",
        "timestamp_local_floating",
        "timestamp_local",
        "timestamp_utc",
        "measurement_end_utc",
        "timestamp_status",
        "count_bikes_per_hour",
        "count_nb",
        "count_sb",
        "temperature_c",
        "precipitation_mm",
        "wind_speed_kmh",
    ]
    frame = frame[columns].sort_values("timestamp_local_floating").reset_index(drop=True)
    for column in ["timestamp_local_floating", "timestamp_local"]:
        frame[column] = pd.to_datetime(frame[column], errors="coerce").dt.strftime(
            "%Y-%m-%dT%H:%M:%S%z"
        )
    for column in ["timestamp_utc", "measurement_end_utc"]:
        frame[column] = pd.to_datetime(frame[column], utc=True, errors="coerce").dt.strftime(
            "%Y-%m-%dT%H:%M:%S%z"
        )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(output_path, index=False, compression={"method": "gzip", "mtime": 0})
    return frame


def load_v2_normalized(path: Path, timezone_name: str) -> pd.DataFrame:
    """Read the UTC-keyed V2 extract and reconstruct local clock time."""

    frame = pd.read_csv(path, compression="infer")
    frame["timestamp_local_floating"] = pd.to_datetime(
        frame["timestamp_local_floating"], errors="coerce"
    )
    for column in ["timestamp_utc", "measurement_end_utc"]:
        frame[column] = pd.to_datetime(frame[column], utc=True, errors="coerce")
    frame["timestamp_local"] = frame["timestamp_utc"].dt.tz_convert(timezone_name)
    return frame.sort_values(["timestamp_utc", "timestamp_local_floating"], na_position="last").reset_index(
        drop=True
    )
