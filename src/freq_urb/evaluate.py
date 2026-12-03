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


V2_METHODS = [
    "baseline_last_week",
    "baseline_four_week_mean",
    "ridge",
    "random_forest",
    "gradient_boosting",
]


def _v2_common_rows(predictions: pd.DataFrame, split: str, methods: list[str]) -> pd.DataFrame:
    required = ["observation", *methods]
    return predictions.loc[predictions["split"].eq(split)].dropna(subset=required).copy()


def build_score_table_v2(
    predictions: pd.DataFrame, split: str, methods: list[str] | None = None
) -> pd.DataFrame:
    """Score V2 methods on one identical complete-row comparison set."""

    methods = methods or V2_METHODS
    rows = _v2_common_rows(predictions, split, methods)
    if rows.empty:
        raise ValueError(f"No common complete rows available for V2 split={split}")
    last_week_mae = score_predictions(rows["observation"], rows["baseline_last_week"])
    four_week_mae = score_predictions(rows["observation"], rows["baseline_four_week_mean"])
    output = []
    for method in methods:
        mae = score_predictions(rows["observation"], rows[method])
        output.append(
            {
                "split": split,
                "method": method,
                "n_common_slots": len(rows),
                "n_common_dates": rows["target_date"].nunique(),
                "mae_bikes_per_hour": mae,
                "gain_vs_last_week_pct": relative_gain(last_week_mae, mae),
                "gain_vs_four_week_pct": relative_gain(four_week_mae, mae),
            }
        )
    return pd.DataFrame(output)


def build_coverage_table_v2(
    predictions: pd.DataFrame, split: str, methods: list[str] | None = None
) -> pd.DataFrame:
    """Report method-specific coverage separately from the common score set."""

    methods = methods or V2_METHODS
    rows = predictions.loc[predictions["split"].eq(split)]
    observation_rows = rows.loc[rows["observation"].notna()]
    output = []
    for method in methods:
        available = observation_rows.loc[observation_rows[method].notna()]
        output.append(
            {
                "split": split,
                "method": method,
                "n_observed_slots": len(observation_rows),
                "n_available_slots": len(available),
                "n_available_dates": available["target_date"].nunique(),
                "coverage_pct_of_observed": 100 * len(available) / len(observation_rows),
            }
        )
    return pd.DataFrame(output)


def validate_v2_prediction_columns(predictions: pd.DataFrame) -> None:
    """Validate the traceability columns exported by the V2 pipeline."""

    required = {
        "site",
        "target_date",
        "target_timestamp_local",
        "target_timestamp_utc",
        "forecast_origin_local",
        "forecast_origin_utc",
        "observation",
        *V2_METHODS,
        "split",
    }
    missing = required.difference(predictions.columns)
    if missing:
        raise ValueError(f"Missing V2 prediction columns: {sorted(missing)}")
    if predictions["target_timestamp_utc"].duplicated().any():
        raise ValueError("V2 prediction table contains duplicate UTC target instants")
