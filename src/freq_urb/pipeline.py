"""Train, select, evaluate, and publish the final experiment."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .config import CONFIG, DATA_PROCESSED, DATA_RAW, FIGURES, RESULTS
from .data import download_counter, download_weather, load_normalized, save_normalized
from .evaluate import build_score_table, validate_prediction_columns
from .features import FEATURE_COLUMNS, build_features
from .models import make_models


MODEL_NAMES = ["ridge", "random_forest", "gradient_boosting"]


def ensure_data(force_download: bool = False) -> Path:
    normalized_path = DATA_PROCESSED / "modeling_table.csv.gz"
    counter_path = DATA_RAW / f"seattle_counter_{CONFIG.start_date}_{CONFIG.end_date}.json"
    weather_path = DATA_RAW / f"open_meteo_{CONFIG.start_date}_{CONFIG.end_date}.json"
    if normalized_path.exists() and not force_download:
        return normalized_path
    DATA_RAW.mkdir(parents=True, exist_ok=True)
    counter = download_counter(CONFIG.start_date, CONFIG.end_date, counter_path)
    weather = download_weather(CONFIG.start_date, CONFIG.end_date, weather_path)
    save_normalized(counter, weather, normalized_path)
    return normalized_path


def assign_split(timestamp: pd.Series) -> pd.Series:
    date = timestamp.dt.date
    return pd.Series(
        np.where(
            date <= pd.Timestamp(CONFIG.train_end).date(),
            "train",
            np.where(date <= pd.Timestamp(CONFIG.validation_end).date(), "validation", "test"),
        ),
        index=timestamp.index,
        dtype="string",
    )


def run_experiment() -> tuple[pd.DataFrame, pd.DataFrame, str]:
    """Run the configured experiment and write the published predictions/scores."""

    normalized_path = ensure_data()
    raw = load_normalized(normalized_path)
    frame = build_features(raw)
    frame["split"] = assign_split(frame["timestamp_local"])
    frame = frame.dropna(subset=["lag_168", *FEATURE_COLUMNS, CONFIG.target_column]).copy()

    train = frame.loc[frame["split"].eq("train")]
    validation = frame.loc[frame["split"].eq("validation")]
    test = frame.loc[frame["split"].eq("test")]
    if train.empty or validation.empty or test.empty:
        raise ValueError("Each train, validation, and test split must contain rows")

    predictions = frame[["site", "timestamp_local", CONFIG.target_column, "lag_168", "split"]].rename(
        columns={CONFIG.target_column: "observation", "lag_168": "baseline_prediction"}
    )
    models = make_models(CONFIG.random_state)
    for name, model in models.items():
        model.fit(train[FEATURE_COLUMNS], train[CONFIG.target_column])
        # Counts cannot be negative; this deterministic post-processing is
        # applied to every model before scoring and publication.
        predictions.loc[validation.index, name] = np.clip(
            model.predict(validation[FEATURE_COLUMNS]), 0, None
        )
        predictions.loc[test.index, name] = np.clip(model.predict(test[FEATURE_COLUMNS]), 0, None)
    predictions = predictions.dropna(subset=["baseline_prediction", *MODEL_NAMES]).copy()
    predictions["timestamp_local"] = predictions["timestamp_local"].dt.strftime("%Y-%m-%d %H:%M:%S")
    validate_prediction_columns(predictions)

    validation_scores = build_score_table(predictions, "validation", MODEL_NAMES)
    test_scores = build_score_table(predictions, "test", MODEL_NAMES)
    scores = pd.concat([validation_scores, test_scores], ignore_index=True)
    selected = (
        validation_scores.loc[validation_scores["model"].ne("baseline_last_week")]
        .sort_values("mae_bikes_per_hour")
        .iloc[0]["model"]
    )
    scores["selected_on_validation"] = scores["model"].eq(selected)
    scores["comparison_note"] = "Same complete slots for all rows in a split; no retraining on validation/test."

    RESULTS.mkdir(parents=True, exist_ok=True)
    predictions.to_csv(
        RESULTS / "predictions_final.csv.gz",
        index=False,
        compression={"method": "gzip", "mtime": 0},
        float_format="%.6f",
    )
    scores.to_csv(RESULTS / "score_table.csv", index=False, float_format="%.6f")
    by_hour = build_by_hour_table(predictions, "test", selected)
    by_hour.to_csv(RESULTS / "score_by_hour_test.csv", index=False, float_format="%.6f")
    (RESULTS / "selected_model.txt").write_text(selected + "\n", encoding="utf-8")
    return predictions, scores, selected


def build_by_hour_table(predictions: pd.DataFrame, split: str, selected: str) -> pd.DataFrame:
    rows = predictions.loc[predictions["split"].eq(split)].copy()
    rows["hour"] = pd.to_datetime(rows["timestamp_local"]).dt.hour
    records = []
    for hour, group in rows.groupby("hour"):
        records.append(
            {
                "hour_local": int(hour),
                "n_slots": len(group),
                "baseline_mae_bikes_per_hour": float(
                    np.mean(np.abs(group["observation"] - group["baseline_prediction"]))
                ),
                "selected_model_mae_bikes_per_hour": float(
                    np.mean(np.abs(group["observation"] - group[selected]))
                ),
                "selected_model": selected,
            }
        )
    return pd.DataFrame(records)


if __name__ == "__main__":
    run_experiment()
