"""Train, select, evaluate, and publish the final experiment."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .config import (
    CONFIG,
    DATA_PROCESSED,
    DATA_RAW,
    FIGURES,
    RESULTS,
    V2_CONFIG,
    V2_RESULTS,
)
from .data import (
    download_counter,
    download_weather,
    load_normalized,
    load_v2_normalized,
    normalize_counter_v2,
    normalize_weather_v2,
    save_normalized,
    save_v2_normalized,
)
from .evaluate import (
    V2_METHODS,
    build_coverage_table_v2,
    build_score_table,
    build_score_table_v2,
    validate_prediction_columns,
    validate_v2_prediction_columns,
)
from .features import FEATURE_COLUMNS, V2_FEATURE_COLUMNS, build_decision_features, build_features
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


def ensure_v2_data(force_download: bool = False) -> Path:
    """Prepare the UTC-keyed extract used by the available-at-18:00 V2."""

    normalized_path = DATA_PROCESSED / "v2_modeling_table.csv.gz"
    counter_path = DATA_RAW / f"seattle_counter_{V2_CONFIG.data_start_date}_{V2_CONFIG.data_end_date}.json"
    weather_path = DATA_RAW / f"open_meteo_{V2_CONFIG.data_start_date}_{V2_CONFIG.data_end_date}.json"
    if normalized_path.exists() and not force_download:
        return normalized_path
    DATA_RAW.mkdir(parents=True, exist_ok=True)
    if force_download or not counter_path.exists():
        download_counter(V2_CONFIG.data_start_date, V2_CONFIG.data_end_date, counter_path)
    if force_download or not weather_path.exists():
        download_weather(V2_CONFIG.data_start_date, V2_CONFIG.data_end_date, weather_path)
    counter = normalize_counter_v2(counter_path, V2_CONFIG.timezone)
    weather = normalize_weather_v2(weather_path, V2_CONFIG.timezone)
    save_v2_normalized(counter, weather, normalized_path)
    return normalized_path


def _v2_dates(frame: pd.DataFrame) -> pd.Series:
    return pd.to_datetime(frame["target_date"], errors="coerce").dt.date


def _v2_trace_columns() -> list[str]:
    return [
        "site",
        "target_date",
        "target_hour_local",
        "target_timestamp_local",
        "target_timestamp_utc",
        "forecast_origin_local",
        "forecast_origin_utc",
        "latest_count_source_local",
        "latest_count_source_utc",
        "baseline_last_week_source_local",
        "baseline_four_week_source_local",
        "count_last_completed",
        "count_recent_mean_6h",
        "count_recent_mean_24h",
        "recent_6h_n",
        "recent_24h_n",
        "observation",
        "baseline_last_week",
        "baseline_four_week_mean",
        "weather_features_enabled",
        "weather_exclusion_reason",
    ]


def _format_v2_timestamps(frame: pd.DataFrame) -> pd.DataFrame:
    output = frame.copy()
    columns = [
        "target_timestamp_local",
        "target_timestamp_utc",
        "forecast_origin_local",
        "forecast_origin_utc",
        "latest_count_source_local",
        "latest_count_source_utc",
    ]
    for column in columns:
        output[column] = output[column].map(
            lambda value: None if pd.isna(value) else pd.Timestamp(value).isoformat()
        )
    return output


def _v2_prediction_rows(
    frame: pd.DataFrame,
    date_start: str,
    date_end: str,
    split: str,
    window_name: str,
) -> pd.DataFrame:
    dates = _v2_dates(frame)
    selected = frame.loc[
        dates.between(pd.Timestamp(date_start).date(), pd.Timestamp(date_end).date())
    ].copy()
    selected["split"] = split
    selected["evaluation_window"] = window_name
    return selected


def _fit_v2_models(
    train: pd.DataFrame, predict_rows: pd.DataFrame, random_state: int
) -> pd.DataFrame:
    output = predict_rows.copy()
    train_ready = train.dropna(subset=["observation", *V2_FEATURE_COLUMNS])
    predict_ready = output.dropna(subset=V2_FEATURE_COLUMNS)
    if train_ready.empty or predict_ready.empty:
        return output
    models = make_models(random_state)
    for name, model in models.items():
        model.fit(train_ready[V2_FEATURE_COLUMNS], train_ready["observation"])
        output.loc[predict_ready.index, name] = np.clip(
            model.predict(predict_ready[V2_FEATURE_COLUMNS]), 0, None
        )
    return output


def run_v2_experiment() -> tuple[pd.DataFrame, pd.DataFrame, str]:
    """Run the next-day-at-18:00 protocol and publish it under results/v2."""

    normalized_path = ensure_v2_data()
    normalized = load_v2_normalized(normalized_path, V2_CONFIG.timezone)
    features = build_decision_features(normalized, V2_CONFIG)
    features["split"] = "not_evaluated"
    features["evaluation_window"] = "not_evaluated"
    all_predictions: list[pd.DataFrame] = []

    date_series = _v2_dates(features)
    for window_name, start_date, end_date in V2_CONFIG.validation_windows:
        train = features.loc[date_series < pd.Timestamp(start_date).date()]
        validation = _v2_prediction_rows(features, start_date, end_date, "validation", window_name)
        validation = _fit_v2_models(train, validation, V2_CONFIG.random_state)
        all_predictions.append(validation)

    train = features.loc[date_series < pd.Timestamp(V2_CONFIG.test_start).date()]
    test = _v2_prediction_rows(
        features,
        V2_CONFIG.test_start,
        V2_CONFIG.test_end,
        "test",
        V2_CONFIG.test_name,
    )
    test = _fit_v2_models(train, test, V2_CONFIG.random_state)
    all_predictions.append(test)

    predictions = pd.concat(all_predictions, ignore_index=True, sort=False)
    for column in ["ridge", "random_forest", "gradient_boosting"]:
        if column not in predictions:
            predictions[column] = np.nan
    predictions = _format_v2_timestamps(predictions)
    predictions = predictions[
        _v2_trace_columns()
        + ["ridge", "random_forest", "gradient_boosting", "split", "evaluation_window"]
    ]
    validate_v2_prediction_columns(predictions)

    window_scores: list[pd.DataFrame] = []
    for window_name, _, _ in V2_CONFIG.validation_windows:
        rows = predictions.loc[predictions["evaluation_window"].eq(window_name)].copy()
        scored = build_score_table_v2(rows, "validation")
        scored.insert(1, "evaluation_window", window_name)
        window_scores.append(scored)
    validation_window_scores = pd.concat(window_scores, ignore_index=True)
    selection_summary = (
        validation_window_scores.groupby("method", as_index=False)
        .agg(
            mean_validation_mae_bikes_per_hour=("mae_bikes_per_hour", "mean"),
            min_validation_mae_bikes_per_hour=("mae_bikes_per_hour", "min"),
            max_validation_mae_bikes_per_hour=("mae_bikes_per_hour", "max"),
            n_validation_windows=("evaluation_window", "nunique"),
        )
        .sort_values("mean_validation_mae_bikes_per_hour")
    )
    selected = selection_summary.iloc[0]["method"]
    validation_scores = build_score_table_v2(predictions, "validation")
    test_scores = build_score_table_v2(predictions, "test")
    scores = pd.concat([validation_scores, test_scores], ignore_index=True)
    scores["selected_on_validation"] = scores["method"].eq(selected)
    scores["comparison_note"] = (
        "Common complete rows include both baselines and all models; method coverage is reported separately."
    )
    coverage = pd.concat(
        [
            build_coverage_table_v2(predictions, "validation"),
            build_coverage_table_v2(predictions, "test"),
        ],
        ignore_index=True,
    )

    V2_RESULTS.mkdir(parents=True, exist_ok=True)
    predictions.to_csv(
        V2_RESULTS / "predictions_final.csv.gz",
        index=False,
        compression={"method": "gzip", "mtime": 0},
        float_format="%.6f",
    )
    scores.to_csv(V2_RESULTS / "score_table.csv", index=False, float_format="%.6f")
    coverage.to_csv(V2_RESULTS / "coverage_table.csv", index=False, float_format="%.6f")
    validation_window_scores.to_csv(
        V2_RESULTS / "validation_window_scores.csv", index=False, float_format="%.6f"
    )
    selection_summary.to_csv(
        V2_RESULTS / "selection_summary.csv", index=False, float_format="%.6f"
    )
    (V2_RESULTS / "selected_method.txt").write_text(selected + "\n", encoding="utf-8")

    example = predictions.loc[
        predictions["target_timestamp_local"].astype(str).str.startswith("2026-07-14T21:00:00")
    ]
    if example.empty:
        example = predictions.loc[predictions["split"].eq("test")].head(1)
    example.to_csv(V2_RESULTS / "feature_trace_tuesday_21h.csv", index=False, float_format="%.6f")
    return predictions, scores, selected


if __name__ == "__main__":
    run_experiment()
