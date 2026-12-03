"""Feature construction with an explicit no-future-information contract."""

from __future__ import annotations

import json
from datetime import time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import holidays

from .config import V2_CONFIG


FEATURE_COLUMNS = [
    "hour_sin",
    "hour_cos",
    "dow_sin",
    "dow_cos",
    "is_weekend",
    "is_holiday",
    "month_sin",
    "month_cos",
    "lag_24",
    "lag_168",
    "rolling_mean_24h_lagged",
    "temperature_lag_1h",
    "precipitation_lag_1h",
    "wind_speed_lag_1h",
]


V2_FEATURE_COLUMNS = [
    "target_hour_sin",
    "target_hour_cos",
    "target_dow_sin",
    "target_dow_cos",
    "is_weekend",
    "is_holiday",
    "target_month_sin",
    "target_month_cos",
    "count_last_completed",
    "count_recent_mean_6h",
    "count_recent_mean_24h",
]

# V2.1 C gives the ML models exactly the two weekly references that are
# already available to the autonomous baseline methods. V2 and V2.1 B keep
# the historical feature set unchanged for the controlled ablation.
V21_BASE_FEATURE_COLUMNS = list(V2_FEATURE_COLUMNS)
V21_ENRICHED_FEATURE_COLUMNS = V21_BASE_FEATURE_COLUMNS + [
    "baseline_last_week",
    "baseline_four_week_mean",
]


def build_features(frame: pd.DataFrame) -> pd.DataFrame:
    """Create features known at the beginning of each local hourly slot.

    Lagged counts and lagged weather are based only on rows strictly before the
    target slot. The current-hour weather is deliberately not used: a historical
    observation of it would not be available at production forecast time.
    """

    result = frame.copy().sort_values("timestamp_local").reset_index(drop=True)
    timestamp = result["timestamp_local"]
    hour = timestamp.dt.hour
    dow = timestamp.dt.dayofweek
    month = timestamp.dt.month

    result["hour_sin"] = np.sin(2 * np.pi * hour / 24)
    result["hour_cos"] = np.cos(2 * np.pi * hour / 24)
    result["dow_sin"] = np.sin(2 * np.pi * dow / 7)
    result["dow_cos"] = np.cos(2 * np.pi * dow / 7)
    result["is_weekend"] = (dow >= 5).astype(int)
    us_holidays = holidays.US(years=range(timestamp.dt.year.min(), timestamp.dt.year.max() + 1))
    result["is_holiday"] = timestamp.dt.date.map(lambda day: int(day in us_holidays))
    result["month_sin"] = np.sin(2 * np.pi * (month - 1) / 12)
    result["month_cos"] = np.cos(2 * np.pi * (month - 1) / 12)

    # Local timestamps are intentionally naive: the source reports local clock
    # slots. Explicit timestamp joins avoid assuming a fixed row count over DST.
    lookup = result[["timestamp_local", "count_bikes_per_hour"]].rename(
        columns={"timestamp_local": "source_timestamp", "count_bikes_per_hour": "source_value"}
    )
    for name, delta in [("lag_24", pd.Timedelta(hours=24)), ("lag_168", pd.Timedelta(days=7))]:
        left = result[["timestamp_local"]].copy()
        left["source_timestamp"] = left["timestamp_local"] - delta
        left = left.merge(lookup, on="source_timestamp", how="left")
        result[name] = left["source_value"].to_numpy()

    result["rolling_mean_24h_lagged"] = (
        result["count_bikes_per_hour"].shift(1).rolling(24, min_periods=12).mean().to_numpy()
    )
    for source, target in [
        ("temperature_c", "temperature_lag_1h"),
        ("precipitation_mm", "precipitation_lag_1h"),
        ("wind_speed_kmh", "wind_speed_lag_1h"),
    ]:
        result[target] = result[source].shift(1)
    return result


def _local_wall_timestamp(value: pd.Timestamp, timezone_name: str) -> pd.Timestamp:
    """Localize a naive wall-clock timestamp, returning NaT for DST ambiguity."""

    if pd.isna(value):
        return pd.NaT
    return pd.Timestamp(value).tz_localize(
        timezone_name, ambiguous="NaT", nonexistent="NaT"
    )


def _same_local_slot(target_local: pd.Timestamp, days_before: int, timezone_name: str) -> pd.Timestamp:
    """Return the same local clock slot on a prior calendar date."""

    naive = target_local.tz_localize(None) - pd.Timedelta(days=days_before)
    return _local_wall_timestamp(naive, timezone_name)


def _format_timestamp(value: Any) -> str | None:
    if pd.isna(value):
        return None
    return pd.Timestamp(value).isoformat()


def build_decision_features(
    frame: pd.DataFrame, config: Any = V2_CONFIG
) -> pd.DataFrame:
    """Build next-day features available at 18:00 on the previous local day.

    The target rows are valid UTC instants from the counter. Each target date
    gets one forecast origin: 18:00 local time on the previous calendar day.
    Historical counter features are restricted to measurement intervals whose
    end is no later than that origin. No current-day target observation or
    realized weather is used.
    """

    required = {
        "timestamp_utc",
        "measurement_end_utc",
        "count_bikes_per_hour",
        "timestamp_status",
    }
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"V2 source table is missing columns: {sorted(missing)}")

    source = frame.copy()
    source["timestamp_utc"] = pd.to_datetime(source["timestamp_utc"], utc=True, errors="coerce")
    source["measurement_end_utc"] = pd.to_datetime(
        source["measurement_end_utc"], utc=True, errors="coerce"
    )
    source["count_bikes_per_hour"] = pd.to_numeric(
        source["count_bikes_per_hour"], errors="coerce"
    )
    valid_source = source.loc[
        source["timestamp_status"].eq("valid")
        & source["timestamp_utc"].notna()
        & source["count_bikes_per_hour"].notna()
    ].copy()
    if valid_source["timestamp_utc"].duplicated().any():
        raise ValueError("Two source rows map to the same UTC instant")
    valid_source["timestamp_local"] = valid_source["timestamp_utc"].dt.tz_convert(config.timezone)
    lookup = valid_source.set_index("timestamp_utc")["count_bikes_per_hour"]

    target = valid_source.copy()
    target["target_timestamp_utc"] = target["timestamp_utc"]
    target["target_timestamp_local"] = target["timestamp_local"]
    target["target_date"] = target["target_timestamp_local"].dt.strftime("%Y-%m-%d")
    target["target_hour_local"] = target["target_timestamp_local"].dt.hour.astype(int)
    target["target_dow"] = target["target_timestamp_local"].dt.dayofweek.astype(int)
    target["target_month"] = target["target_timestamp_local"].dt.month.astype(int)

    holiday_years = range(
        target["target_timestamp_local"].dt.year.min(),
        target["target_timestamp_local"].dt.year.max() + 1,
    )
    us_holidays = holidays.US(years=holiday_years)
    target["is_weekend"] = (target["target_dow"] >= 5).astype(int)
    target["is_holiday"] = target["target_timestamp_local"].dt.date.map(
        lambda value: int(value in us_holidays)
    )
    target["target_hour_sin"] = np.sin(2 * np.pi * target["target_hour_local"] / 24)
    target["target_hour_cos"] = np.cos(2 * np.pi * target["target_hour_local"] / 24)
    target["target_dow_sin"] = np.sin(2 * np.pi * target["target_dow"] / 7)
    target["target_dow_cos"] = np.cos(2 * np.pi * target["target_dow"] / 7)
    target["target_month_sin"] = np.sin(2 * np.pi * (target["target_month"] - 1) / 12)
    target["target_month_cos"] = np.cos(2 * np.pi * (target["target_month"] - 1) / 12)

    origin_by_date: dict[str, pd.Timestamp] = {}
    recent_by_date: dict[str, dict[str, Any]] = {}
    for date_text in target["target_date"].drop_duplicates().sort_values():
        target_date = pd.Timestamp(date_text).date()
        origin_naive = pd.Timestamp(
            target_date - timedelta(days=1)
        ) + pd.Timedelta(hours=config.decision_hour_local, minutes=config.decision_minute_local)
        origin_local = origin_naive.tz_localize(config.timezone, ambiguous="NaT", nonexistent="NaT")
        if pd.isna(origin_local):
            raise ValueError(f"Forecast origin is not a valid local time: {date_text}")
        origin_utc = origin_local.tz_convert("UTC")
        origin_by_date[date_text] = origin_local
        available = valid_source.loc[
            (valid_source["measurement_end_utc"] <= origin_utc)
            & (valid_source["measurement_end_utc"] > origin_utc - pd.Timedelta(hours=24))
        ].sort_values("measurement_end_utc")
        available_6h = available.loc[
            available["measurement_end_utc"] > origin_utc - pd.Timedelta(hours=6)
        ]
        latest = available.loc[available["measurement_end_utc"].eq(origin_utc)]
        recent_by_date[date_text] = {
            "origin_utc": origin_utc,
            "latest": latest.iloc[-1] if not latest.empty else None,
            "mean_6h": available_6h["count_bikes_per_hour"].mean()
            if len(available_6h) >= 4
            else np.nan,
            "mean_24h": available["count_bikes_per_hour"].mean()
            if len(available) >= 18
            else np.nan,
            "n_6h": len(available_6h),
            "n_24h": len(available),
        }

    target["forecast_origin_local"] = target["target_date"].map(origin_by_date)
    target["forecast_origin_utc"] = target["target_date"].map(
        lambda value: recent_by_date[value]["origin_utc"]
    )
    target["count_recent_mean_6h"] = target["target_date"].map(
        lambda value: recent_by_date[value]["mean_6h"]
    )
    target["count_recent_mean_24h"] = target["target_date"].map(
        lambda value: recent_by_date[value]["mean_24h"]
    )
    target["recent_6h_n"] = target["target_date"].map(lambda value: recent_by_date[value]["n_6h"])
    target["recent_24h_n"] = target["target_date"].map(lambda value: recent_by_date[value]["n_24h"])
    target["count_last_completed"] = target["target_date"].map(
        lambda value: (
            recent_by_date[value]["latest"]["count_bikes_per_hour"]
            if recent_by_date[value]["latest"] is not None
            else np.nan
        )
    )
    target["latest_count_source_utc"] = target["target_date"].map(
        lambda value: (
            recent_by_date[value]["latest"]["timestamp_utc"]
            if recent_by_date[value]["latest"] is not None
            else pd.NaT
        )
    )
    target["latest_count_source_local"] = target["latest_count_source_utc"].dt.tz_convert(
        config.timezone
    )

    def lookup_local(local_timestamp: pd.Timestamp) -> float:
        if pd.isna(local_timestamp):
            return np.nan
        utc_timestamp = local_timestamp.tz_convert("UTC")
        return float(lookup.get(utc_timestamp, np.nan))

    target["baseline_last_week"] = target["target_timestamp_local"].map(
        lambda value: lookup_local(_same_local_slot(value, 7, config.timezone))
    )
    baseline_source_lists: list[str] = []
    baseline_four_week_values: list[float] = []
    baseline_four_week_counts: list[int] = []
    for value in target["target_timestamp_local"]:
        source_timestamps = [_same_local_slot(value, days, config.timezone) for days in [7, 14, 21, 28]]
        values = [lookup_local(source_timestamp) for source_timestamp in source_timestamps]
        baseline_source_lists.append(
            json.dumps([_format_timestamp(source_timestamp) for source_timestamp in source_timestamps])
        )
        baseline_four_week_counts.append(int(np.isfinite(values).sum()))
        baseline_four_week_values.append(float(np.mean(values)) if all(np.isfinite(values)) else np.nan)
    target["baseline_four_week_mean"] = baseline_four_week_values
    target["baseline_four_week_n"] = baseline_four_week_counts
    target["baseline_last_week_source_local"] = target["target_timestamp_local"].map(
        lambda value: _format_timestamp(_same_local_slot(value, 7, config.timezone))
    )
    target["baseline_four_week_source_local"] = baseline_source_lists
    target["weather_features_enabled"] = bool(config.weather_features_enabled)
    target["weather_exclusion_reason"] = config.weather_exclusion_reason
    target = target.rename(columns={"count_bikes_per_hour": "observation"})
    return target.sort_values("target_timestamp_utc").reset_index(drop=True)
