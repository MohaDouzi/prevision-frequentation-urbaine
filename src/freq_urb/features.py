"""Feature construction with an explicit no-future-information contract."""

from __future__ import annotations

import numpy as np
import pandas as pd
import holidays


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
