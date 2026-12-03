"""Metric and prediction-table utilities."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error


def score_predictions(y_true: pd.Series, predictions: pd.Series) -> float:
    """Return MAE in the original counter unit: detected bicycles per hour."""

    return float(mean_absolute_error(y_true, predictions))


def relative_gain(baseline_mae: float, model_mae: float) -> float:
    """Return the model improvement versus baseline as a percentage."""

    return float(100 * (baseline_mae - model_mae) / baseline_mae)


def build_score_table(predictions: pd.DataFrame, split: str, model_names: list[str]) -> pd.DataFrame:
    """Score all models on the same complete rows of one split."""

    rows = predictions.loc[predictions["split"].eq(split)].copy()
    rows = rows.dropna(subset=["observation", "baseline_prediction", *model_names])
    baseline_mae = score_predictions(rows["observation"], rows["baseline_prediction"])
    output = [
        {
            "split": split,
            "model": "baseline_last_week",
            "n_slots": len(rows),
            "mae_bikes_per_hour": baseline_mae,
            "relative_gain_vs_baseline_pct": 0.0,
        }
    ]
    for name in model_names:
        mae = score_predictions(rows["observation"], rows[name])
        output.append(
            {
                "split": split,
                "model": name,
                "n_slots": len(rows),
                "mae_bikes_per_hour": mae,
                "relative_gain_vs_baseline_pct": relative_gain(baseline_mae, mae),
            }
        )
    return pd.DataFrame(output)


def validate_prediction_columns(predictions: pd.DataFrame) -> None:
    """Fail fast if a published prediction table is not independently auditable."""

    required = {
        "site",
        "timestamp_local",
        "observation",
        "baseline_prediction",
        "ridge",
        "random_forest",
        "gradient_boosting",
        "split",
    }
    missing = required.difference(predictions.columns)
    if missing:
        raise ValueError(f"Missing prediction columns: {sorted(missing)}")
    if predictions["timestamp_local"].duplicated().any():
        raise ValueError("Prediction table contains duplicate time slots")
