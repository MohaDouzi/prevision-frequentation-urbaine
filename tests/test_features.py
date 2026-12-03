import numpy as np
import pandas as pd

from freq_urb.config import V2_CONFIG
from freq_urb.features import (
    FEATURE_COLUMNS,
    V2_FEATURE_COLUMNS,
    build_decision_features,
    build_features,
)
from freq_urb.pipeline import training_rows_available_at_origin


def make_hourly_frame(rows: int = 220) -> pd.DataFrame:
    timestamp = pd.date_range("2024-01-01", periods=rows, freq="h")
    values = np.arange(rows, dtype=float)
    return pd.DataFrame(
        {
            "site": "test",
            "timestamp_local": timestamp,
            "count_bikes_per_hour": values,
            "count_nb": values / 2,
            "count_sb": values / 2,
            "temperature_c": values,
            "precipitation_mm": values / 100,
            "wind_speed_kmh": values / 10,
        }
    )


def test_feature_set_is_complete_and_lagged():
    raw = make_hourly_frame()
    features = build_features(raw)
    assert set(FEATURE_COLUMNS).issubset(features.columns)
    # At t=168h, the weekly reference is the observation at t=0.
    assert features.loc[168, "lag_168"] == 0
    # The current observation is not used in the rolling feature.
    assert features.loc[30, "rolling_mean_24h_lagged"] == np.mean(np.arange(6, 30))
    # Weather features are explicitly lagged one row.
    assert features.loc[50, "temperature_lag_1h"] == raw.loc[49, "temperature_c"]


def test_holiday_flag_is_deterministic():
    features = build_features(make_hourly_frame())
    new_year = features.loc[features["timestamp_local"].dt.date.eq(pd.Timestamp("2024-01-01").date())]
    assert new_year["is_holiday"].eq(1).all()


def make_decision_frame() -> pd.DataFrame:
    timezone = V2_CONFIG.timezone
    timestamps = pd.date_range(
        "2026-06-01 00:00", "2026-07-20 23:00", freq="h", tz=timezone
    )
    values = np.arange(len(timestamps), dtype=float)
    utc = timestamps.tz_convert("UTC")
    return pd.DataFrame(
        {
            "site": "test",
            "timestamp_local_floating": timestamps.tz_localize(None),
            "timestamp_utc": utc,
            "measurement_end_utc": utc + pd.Timedelta(hours=1),
            "timestamp_status": "valid",
            "count_bikes_per_hour": values,
            "count_nb": values / 2,
            "count_sb": values / 2,
            "temperature_c": values,
            "precipitation_mm": values / 100,
            "wind_speed_kmh": values / 10,
        }
    )


def test_v2_features_are_frozen_at_monday_18_for_tuesday_21():
    raw = make_decision_frame()
    first = build_decision_features(raw, V2_CONFIG)
    origin = pd.Timestamp("2026-07-13 18:00", tz=V2_CONFIG.timezone).tz_convert("UTC")
    mutated = raw.copy()
    future = mutated["timestamp_utc"] > origin
    mutated.loc[future, "count_bikes_per_hour"] += 1_000_000
    mutated.loc[future, "temperature_c"] += 1_000_000
    second = build_decision_features(mutated, V2_CONFIG)
    target_text = "2026-07-14 21:00"
    target_a = first["target_timestamp_local"].dt.strftime("%Y-%m-%d %H:%M")
    target_b = second["target_timestamp_local"].dt.strftime("%Y-%m-%d %H:%M")
    row_a = first.loc[target_a.eq(target_text)].iloc[0]
    row_b = second.loc[target_b.eq(target_text)].iloc[0]
    pd.testing.assert_series_equal(
        row_a[V2_FEATURE_COLUMNS], row_b[V2_FEATURE_COLUMNS], check_names=False
    )
    assert row_a["forecast_origin_local"].isoformat() == "2026-07-13T18:00:00-07:00"
    assert row_a["latest_count_source_local"].isoformat() == "2026-07-13T17:00:00-07:00"


def test_training_cutoff_accepts_interval_ending_at_18_not_at_19():
    origin = pd.Timestamp("2026-06-30 18:00:00+00:00")
    features = pd.DataFrame(
        {
            "measurement_end_utc": [
                pd.Timestamp("2026-06-30 18:00:00+00:00"),
                pd.Timestamp("2026-06-30 19:00:00+00:00"),
            ],
            "observation": [1.0, 2.0],
        }
    )
    admitted = training_rows_available_at_origin(features, origin)
    assert len(admitted) == 1
    assert admitted.iloc[0]["measurement_end_utc"] == origin
