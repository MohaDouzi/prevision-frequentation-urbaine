import pandas as pd

from freq_urb.config import DATA_RAW, V2_CONFIG
from freq_urb.data import (
    localize_floating_timestamps,
    normalize_counter_v2,
    normalize_weather_utc_v2,
)


def test_utc_conversion_marks_summer_winter_and_dst_rows_without_guessing():
    values = pd.Series(
        [
            "2024-01-15T12:00:00",
            "2024-07-15T12:00:00",
            "2024-03-10T02:00:00",
            "2024-11-03T01:00:00",
        ]
    )
    result = localize_floating_timestamps(values, "America/Los_Angeles")
    assert result.loc[0, "timestamp_utc"].isoformat() == "2024-01-15T20:00:00+00:00"
    assert result.loc[1, "timestamp_utc"].isoformat() == "2024-07-15T19:00:00+00:00"
    assert result.loc[2, "timestamp_status"] == "nonexistent_local_time"
    assert result.loc[3, "timestamp_status"] == "ambiguous_local_time"
    assert result["timestamp_utc"].dropna().is_unique


def test_published_counter_and_utc_weather_join_on_winter_and_summer_instants():
    counter = normalize_counter_v2(
        DATA_RAW / "seattle_counter_2024-01-01_2026-09-30.json", V2_CONFIG.timezone
    )
    weather = normalize_weather_utc_v2(
        DATA_RAW / "open_meteo_utc_2024-01-01_2026-09-30.json", V2_CONFIG.timezone
    )
    cases = [
        ("2024-01-15 12:00:00", "2024-01-15 20:00:00+00:00"),
        ("2024-07-15 12:00:00", "2024-07-15 19:00:00+00:00"),
    ]
    for local_text, utc_text in cases:
        counter_row = counter.loc[
            counter["timestamp_local_floating"].eq(pd.Timestamp(local_text))
        ].iloc[0]
        weather_row = weather.loc[weather["timestamp_utc"].astype(str).eq(utc_text)].iloc[0]
        assert counter_row["timestamp_utc"] == pd.Timestamp(utc_text)
        assert weather_row["timestamp_utc"] == counter_row["timestamp_utc"]
        assert pd.notna(weather_row["temperature_c"])
