#!/usr/bin/env python3
"""Recalculate published metrics from predictions only; no model is trained."""

from pathlib import Path
import argparse
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from freq_urb.evaluate import build_score_table, validate_prediction_columns  # noqa: E402


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--predictions", type=Path, default=ROOT / "results" / "predictions_final.csv.gz")
    parser.add_argument("--output", type=Path, default=ROOT / "results" / "score_table_recalculated.csv")
    args = parser.parse_args()
    predictions = pd.read_csv(args.predictions, compression="infer")
    validate_prediction_columns(predictions)
    models = ["ridge", "random_forest", "gradient_boosting"]
    scores = pd.concat(
        [build_score_table(predictions, split, models) for split in ["validation", "test"]],
        ignore_index=True,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    scores.to_csv(args.output, index=False, float_format="%.6f")
    print(scores.to_string(index=False))
