import pandas as pd
import pytest

from freq_urb.evaluate import (
    build_coverage_table_v2,
    build_score_table,
    build_score_table_v2,
    relative_gain,
    validate_prediction_columns,
)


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


def test_v2_scores_common_rows_and_reports_four_week_coverage():
    predictions = pd.DataFrame(
        {
            "target_date": ["2026-07-01", "2026-07-01", "2026-07-02"],
            "observation": [10, 20, 30],
            "baseline_last_week": [8, 24, 28],
            "baseline_four_week_mean": [9, None, 31],
            "ridge": [10, 22, 32],
            "random_forest": [10, 21, 31],
            "gradient_boosting": [11, 23, 30],
            "split": "test",
        }
    )
    scores = build_score_table_v2(predictions, "test")
    coverage = build_coverage_table_v2(predictions, "test")
    assert scores["n_common_slots"].eq(2).all()
    assert coverage.loc[
        coverage["method"].eq("baseline_four_week_mean"), "n_available_slots"
    ].item() == 2
    assert coverage.loc[coverage["method"].eq("ridge"), "n_available_slots"].item() == 3
