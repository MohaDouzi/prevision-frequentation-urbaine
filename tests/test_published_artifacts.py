from pathlib import Path

import pandas as pd

from freq_urb.evaluate import (
    build_score_table,
    build_score_table_v2,
    validate_prediction_columns,
    validate_v2_prediction_columns,
)


ROOT = Path(__file__).resolve().parents[1]


def test_published_predictions_recalculate_core_scores():
    predictions = pd.read_csv(ROOT / "results" / "predictions_final.csv.gz", compression="infer")
    published = pd.read_csv(ROOT / "results" / "score_table.csv")
    validate_prediction_columns(predictions)
    models = ["ridge", "random_forest", "gradient_boosting"]
    recalculated = pd.concat(
        [build_score_table(predictions, split, models) for split in ["validation", "test"]],
        ignore_index=True,
    )
    pd.testing.assert_frame_equal(
        recalculated.iloc[:, :5].round(6), published.iloc[:, :5].round(6), check_dtype=False
    )


def test_v2_published_predictions_recalculate_scores():
    predictions = pd.read_csv(ROOT / "results" / "v2" / "predictions_final.csv.gz", compression="infer")
    published = pd.read_csv(ROOT / "results" / "v2" / "score_table.csv")
    validate_v2_prediction_columns(predictions)
    recalculated = pd.concat(
        [build_score_table_v2(predictions, split) for split in ["validation", "test"]],
        ignore_index=True,
    )
    pd.testing.assert_frame_equal(
        recalculated.iloc[:, :7].round(6), published.iloc[:, :7].round(6), check_dtype=False
    )
