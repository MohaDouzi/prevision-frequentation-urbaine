import pandas as pd
import pytest

from freq_urb.evaluate import build_score_table, relative_gain, validate_prediction_columns


def test_relative_gain_and_same_rows():
    predictions = pd.DataFrame(
        {
            "site": "test",
            "timestamp_local": ["2026-07-01 00:00:00", "2026-07-01 01:00:00"],
            "observation": [10, 20],
            "baseline_prediction": [8, 24],
            "ridge": [9, 22],
            "random_forest": [10, 21],
            "gradient_boosting": [11, 23],
            "split": "test",
        }
    )
    validate_prediction_columns(predictions)
    scores = build_score_table(predictions, "test", ["ridge", "random_forest", "gradient_boosting"])
    assert scores.loc[scores["model"].eq("baseline_last_week"), "n_slots"].item() == 2
    assert scores.loc[scores["model"].eq("random_forest"), "mae_bikes_per_hour"].item() == 0.5
    assert relative_gain(2.0, 1.0) == 50.0


def test_duplicate_time_slots_are_rejected():
    predictions = pd.DataFrame(
        {
            "site": "test",
            "timestamp_local": ["2026-07-01 00:00:00", "2026-07-01 00:00:00"],
            "observation": [10, 20],
            "baseline_prediction": [8, 24],
            "ridge": [9, 22],
            "random_forest": [10, 21],
            "gradient_boosting": [11, 23],
            "split": "test",
        }
    )
    with pytest.raises(ValueError, match="duplicate"):
        validate_prediction_columns(predictions)
