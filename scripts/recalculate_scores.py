#!/usr/bin/env python3
"""Recalculate published metrics from predictions only; no model is trained."""

from pathlib import Path
import argparse
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from freq_urb.evaluate import (  # noqa: E402
    build_score_table,
    build_score_table_v2,
    validate_prediction_columns,
    validate_v2_prediction_columns,
)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", choices=["v1", "v2", "v21"], default="v2")
    parser.add_argument("--predictions", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.version == "v1":
        args.predictions = args.predictions or ROOT / "results" / "v1" / "predictions_final.csv.gz"
        args.output = args.output or ROOT / "results" / "v1" / "score_table_recalculated.csv"
    elif args.version == "v2":
        args.predictions = args.predictions or ROOT / "results" / "v2" / "predictions_final.csv.gz"
        args.output = args.output or ROOT / "results" / "v2" / "score_table_recalculated.csv"
    else:
        args.predictions = args.predictions or ROOT / "results" / "v2_1" / "predictions_bc.csv.gz"
        args.output = args.output or ROOT / "results" / "v2_1" / "score_table_recalculated.csv"
    predictions = pd.read_csv(args.predictions, compression="infer")
    if args.version == "v1":
        validate_prediction_columns(predictions)
        models = ["ridge", "random_forest", "gradient_boosting"]
        scores = pd.concat(
            [build_score_table(predictions, split, models) for split in ["validation", "test"]],
            ignore_index=True,
        )
    elif args.version == "v2":
        validate_v2_prediction_columns(predictions)
        scores = pd.concat(
            [build_score_table_v2(predictions, split) for split in ["validation", "test"]],
            ignore_index=True,
        )
    else:
        rows = []
        for variant in ["B", "C"]:
            variant_predictions = predictions.loc[predictions["variant"].eq(variant)]
            for split in ["validation", "test"]:
                scored = build_score_table_v2(variant_predictions, split)
                scored.insert(0, "variant", variant)
                rows.append(scored)
        scores = pd.concat(rows, ignore_index=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    scores.to_csv(args.output, index=False, float_format="%.6f")
    print(scores.to_string(index=False))
