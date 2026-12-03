import numpy as np
import pandas as pd

from freq_urb.features import FEATURE_COLUMNS, build_features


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
