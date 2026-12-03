import pandas as pd

from freq_urb.data import localize_floating_timestamps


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
