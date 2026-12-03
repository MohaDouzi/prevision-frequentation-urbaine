#!/usr/bin/env python3
"""Create the final figures from the published extract and predictions."""

from pathlib import Path
import argparse
import sys

import holidays
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from freq_urb.config import (  # noqa: E402
    CONFIG,
    FIGURES,
    RESULTS,
    V1_FIGURES,
    V1_RESULTS,
    V2_CONFIG,
    V2_FIGURES,
    V2_RESULTS,
    V21_FIGURES,
    V21_RESULTS,
)
from freq_urb.data import load_normalized  # noqa: E402


PERIOD = f"{CONFIG.start_date} to {CONFIG.end_date}"


def figure_weekly_profile(raw: pd.DataFrame) -> None:
    frame = raw.copy()
    frame["hour"] = frame["timestamp_local"].dt.hour
    frame["day_type"] = frame["timestamp_local"].dt.dayofweek.map(
        lambda value: "Weekday" if value < 5 else "Weekend"
    )
    profile = frame.groupby(["day_type", "hour"], as_index=False)["count_bikes_per_hour"].mean()
    fig, ax = plt.subplots(figsize=(9, 5.2))
    for label, group in profile.groupby("day_type"):
        ax.plot(group["hour"], group["count_bikes_per_hour"], marker="o", linewidth=2, label=label)
    ax.set_title(f"Hourly bicycle passages by day type\nFremont Bridge, {PERIOD}")
    ax.set_xlabel("Local hour of slot")
    ax.set_ylabel("Mean detected bicycles per hour")
    ax.set_xticks(range(0, 24, 2))
    ax.grid(alpha=0.25)
    ax.legend(title="Day type")
    fig.tight_layout()
    fig.savefig(FIGURES / "figure_01_weekly_profile.png", dpi=180)
    plt.close(fig)


def figure_model_mae(scores: pd.DataFrame) -> None:
    test = scores.loc[scores["split"].eq("test")].copy()
    fig, ax = plt.subplots(figsize=(8.5, 5.2))
    colors = ["#4c78a8" if name == "baseline_last_week" else "#f58518" for name in test["model"]]
    bars = ax.bar(test["model"].str.replace("_", "\n"), test["mae_bikes_per_hour"], color=colors)
    ax.bar_label(bars, fmt="%.1f", padding=3)
    ax.set_title(f"Final test error on identical slots\n{CONFIG.test_start} to {CONFIG.test_end}")
    ax.set_xlabel("Model")
    ax.set_ylabel("MAE (detected bicycles per hour)")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(
        handles=[
            Patch(facecolor="#4c78a8", label="Baseline"),
            Patch(facecolor="#f58518", label="Candidate models"),
        ],
        loc="upper right",
    )
    fig.tight_layout()
    fig.savefig(FIGURES / "figure_02_test_mae.png", dpi=180)
    plt.close(fig)


def figure_example_day(predictions: pd.DataFrame, selected: str) -> str:
    frame = predictions.loc[predictions["split"].eq("test")].copy()
    frame["timestamp_local"] = pd.to_datetime(frame["timestamp_local"])
    frame["date"] = frame["timestamp_local"].dt.date
    daily = frame.groupby("date").apply(
        lambda group: pd.Series(
            {
                "baseline_mae": (group["observation"] - group["baseline_prediction"]).abs().mean(),
                "selected_mae": (group["observation"] - group[selected]).abs().mean(),
            }
        ),
        include_groups=False,
    )
    # Prefer a real day where the selected model is worse than the baseline,
    # making the operational limit easy to discuss.
    candidate = daily.sort_values("selected_mae", ascending=False)
    worse = candidate.loc[candidate["selected_mae"] > candidate["baseline_mae"]]
    chosen_date = (worse if not worse.empty else candidate).index[0]
    day = frame.loc[frame["date"].eq(chosen_date)].sort_values("timestamp_local")
    fig, ax = plt.subplots(figsize=(9, 5.2))
    ax.plot(day["timestamp_local"], day["observation"], marker="o", label="Observed", linewidth=2)
    ax.plot(day["timestamp_local"], day["baseline_prediction"], label="Same slot previous week", linestyle="--")
    ax.plot(day["timestamp_local"], day[selected], label=selected.replace("_", " ").title())
    ax.set_title(
        f"Example test day: {chosen_date}\nFremont Bridge, local time; test {CONFIG.test_start} to {CONFIG.test_end}"
    )
    ax.set_xlabel("Local time")
    ax.set_ylabel("Detected bicycles per hour")
    ax.tick_params(axis="x", rotation=35)
    ax.grid(alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIGURES / "figure_03_example_day.png", dpi=180)
    plt.close(fig)
    rows = day[["timestamp_local", "observation", "baseline_prediction", selected]].copy()
    rows.to_csv(RESULTS / "example_day_predictions.csv", index=False, float_format="%.6f")
    (RESULTS / "example_day.txt").write_text(
        f"date={chosen_date}\nselected_model={selected}\n"
        f"baseline_mae={daily.loc[chosen_date, 'baseline_mae']:.6f}\n"
        f"selected_mae={daily.loc[chosen_date, 'selected_mae']:.6f}\n",
        encoding="utf-8",
    )
    return str(chosen_date)


def _v2_display_name(method: str) -> str:
    return {
        "baseline_last_week": "Same slot previous week",
        "baseline_four_week_mean": "Mean same slot, previous 4 weeks",
        "ridge": "Ridge",
        "random_forest": "Random Forest",
        "gradient_boosting": "Gradient Boosting",
    }.get(method, method.replace("_", " ").title())


def _load_v2_outputs() -> tuple[pd.DataFrame, pd.DataFrame, str, str]:
    predictions = pd.read_csv(V2_RESULTS / "predictions_final.csv.gz", compression="infer")
    predictions["target_timestamp_local"] = pd.to_datetime(
        predictions["target_timestamp_local"], utc=True
    ).dt.tz_convert(V2_CONFIG.timezone)
    scores = pd.read_csv(V2_RESULTS / "score_table.csv")
    selected = (V2_RESULTS / "selected_method.txt").read_text(encoding="utf-8").strip()
    test_baselines = scores.loc[
        scores["split"].eq("test")
        & scores["method"].isin(["baseline_last_week", "baseline_four_week_mean"])
    ]
    best_baseline = test_baselines.sort_values("mae_bikes_per_hour").iloc[0]["method"]
    return predictions, scores, selected, best_baseline


def _v2_daily_rows(predictions: pd.DataFrame, method: str) -> pd.DataFrame:
    test = predictions.loc[predictions["split"].eq("test")].copy()
    records = []
    for date_text, group in test.groupby("target_date"):
        records.append(
            {
                "target_date": date_text,
                "n_slots": len(group),
                "baseline_last_week_mae": (group["observation"] - group["baseline_last_week"]).abs().mean(),
                "baseline_four_week_mae": (
                    group["observation"] - group["baseline_four_week_mean"]
                ).abs().mean(),
                "selected_mae": (group["observation"] - group[method]).abs().mean(),
            }
        )
    return pd.DataFrame(records)


def _plot_v2_day(
    predictions: pd.DataFrame,
    selected: str,
    best_baseline: str,
    date_text: str,
    filename: str,
    title_prefix: str,
) -> None:
    day = predictions.loc[
        predictions["target_date"].eq(date_text) & predictions["split"].eq("test")
    ].sort_values("target_timestamp_local")
    fig, ax = plt.subplots(figsize=(9, 5.2))
    ax.plot(day["target_timestamp_local"], day["observation"], marker="o", linewidth=2, label="Observed")
    ax.plot(
        day["target_timestamp_local"],
        day[best_baseline],
        linestyle="--",
        label=f"Best baseline: {_v2_display_name(best_baseline)}",
    )
    if selected != best_baseline:
        ax.plot(
            day["target_timestamp_local"],
            day[selected],
            label=f"Retained model: {_v2_display_name(selected)}",
        )
    else:
        ax.plot(
            day["target_timestamp_local"],
            day[selected],
            linewidth=2,
            label=f"Retained method: {_v2_display_name(selected)}",
        )
    ax.set_title(
        f"{title_prefix}: {date_text}\nFremont Bridge; test {V2_CONFIG.test_start} to {V2_CONFIG.test_end}"
    )
    ax.set_xlabel("Target local time (America/Los_Angeles)")
    ax.set_ylabel("Detected bicycle passages per hour")
    ax.tick_params(axis="x", rotation=35)
    ax.grid(alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(V2_FIGURES / filename, dpi=180)
    plt.close(fig)
    columns = [
        "target_date",
        "target_timestamp_local",
        "observation",
        "baseline_last_week",
        "baseline_four_week_mean",
    ]
    if selected not in columns:
        columns.append(selected)
    day[columns].to_csv(
        V2_RESULTS / filename.replace(".png", "_predictions.csv"),
        index=False,
        float_format="%.6f",
    )


def _write_v2_error_breakdown(predictions: pd.DataFrame, selected: str) -> None:
    test = predictions.loc[predictions["split"].eq("test")].copy()
    test["target_timestamp_local"] = pd.to_datetime(test["target_timestamp_local"], utc=True).dt.tz_convert(
        V2_CONFIG.timezone
    )
    test["hour_local"] = test["target_timestamp_local"].dt.hour
    test["day_type"] = test["target_timestamp_local"].dt.dayofweek.map(
        lambda value: "weekend" if value >= 5 else "weekday"
    )
    holiday_calendar = holidays.US(years=range(2024, 2027))
    test["holiday_type"] = test["target_timestamp_local"].dt.date.map(
        lambda value: "holiday" if value in holiday_calendar else "non_holiday"
    )
    segments = [
        ("hour", "hour_local"),
        ("day_type", "day_type"),
        ("holiday", "holiday_type"),
    ]
    records = []
    for segment_type, column in segments:
        for segment, group in test.groupby(column):
            records.append(
                {
                    "segment_type": segment_type,
                    "segment": str(segment),
                    "n_slots": len(group),
                    "n_dates": group["target_date"].nunique(),
                    "last_week_mae": (group["observation"] - group["baseline_last_week"]).abs().mean(),
                    "four_week_mae": (
                        group["observation"] - group["baseline_four_week_mean"]
                    ).abs().mean(),
                    "selected_method": selected,
                    "selected_mae": (group["observation"] - group[selected]).abs().mean(),
                }
            )
    pd.DataFrame(records).to_csv(V2_RESULTS / "error_breakdown.csv", index=False, float_format="%.6f")


def make_v2_figures() -> None:
    V2_FIGURES.mkdir(parents=True, exist_ok=True)
    predictions, scores, selected, best_baseline = _load_v2_outputs()
    daily = _v2_daily_rows(predictions, selected)
    complete_days = daily.loc[daily["n_slots"].eq(24)].copy()
    median_error = complete_days["selected_mae"].median()
    ordinary_date = complete_days.iloc[
        (complete_days["selected_mae"] - median_error).abs().argsort().iloc[0]
    ]["target_date"]
    difficult_date = complete_days.sort_values("selected_mae", ascending=False).iloc[0]["target_date"]
    _plot_v2_day(
        predictions,
        selected,
        best_baseline,
        ordinary_date,
        "figure_01_ordinary_day.png",
        "Ordinary test day",
    )
    _plot_v2_day(
        predictions,
        selected,
        best_baseline,
        difficult_date,
        "figure_02_difficult_day.png",
        "Difficult test day",
    )
    test_scores = scores.loc[scores["split"].eq("test")].copy()
    fig, ax = plt.subplots(figsize=(9, 5.2))
    short_labels = {
        "baseline_last_week": "Previous\nweek",
        "baseline_four_week_mean": "Same slot\n4-week mean",
        "ridge": "Ridge",
        "random_forest": "Random\nForest",
        "gradient_boosting": "Gradient\nBoosting",
    }
    bars = ax.bar(
        test_scores["method"].map(short_labels),
        test_scores["mae_bikes_per_hour"],
        color=["#4c78a8" if method.startswith("baseline") else "#f58518" for method in test_scores["method"]],
    )
    ax.bar_label(bars, fmt="%.1f", padding=3)
    ax.set_title(
        f"V2 final test: same complete slots\n{V2_CONFIG.test_start} to {V2_CONFIG.test_end}, local Seattle time"
    )
    ax.set_xlabel("Method")
    ax.set_ylabel("MAE (detected bicycle passages per hour)")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(
        handles=[
            Patch(facecolor="#4c78a8", label="Baselines"),
            Patch(facecolor="#f58518", label="ML models"),
        ]
    )
    fig.tight_layout()
    fig.savefig(V2_FIGURES / "figure_03_score_comparison.png", dpi=180)
    plt.close(fig)
    daily.to_csv(V2_RESULTS / "daily_test_errors.csv", index=False, float_format="%.6f")
    _write_v2_error_breakdown(predictions, selected)
    for label, date_text in [("ordinary", ordinary_date), ("difficult", difficult_date)]:
        row = daily.loc[daily["target_date"].eq(date_text)].iloc[0]
        (V2_RESULTS / f"{label}_day.txt").write_text(
            f"target_date={date_text}\nselected_method={selected}\n"
            f"n_slots={int(row['n_slots'])}\n"
            f"last_week_mae={row['baseline_last_week_mae']:.6f}\n"
            f"four_week_mae={row['baseline_four_week_mae']:.6f}\n"
            f"selected_mae={row['selected_mae']:.6f}\n",
            encoding="utf-8",
        )


def make_v21_figures() -> None:
    """Plot the controlled A/B/C ablation and the cutoff correction."""

    V21_FIGURES.mkdir(parents=True, exist_ok=True)
    scores = pd.read_csv(V21_RESULTS / "abc_scores_by_window.csv")
    validation = scores.loc[scores["split"].eq("validation")].copy()
    validation = (
        validation.groupby(["variant", "method"], as_index=False)["mae_bikes_per_hour"].mean()
    )
    methods = [
        "baseline_last_week",
        "baseline_four_week_mean",
        "ridge",
        "random_forest",
        "gradient_boosting",
    ]
    variants = ["A", "B", "C"]
    labels = {
        "baseline_last_week": "Previous\nweek",
        "baseline_four_week_mean": "4-week\nmean",
        "ridge": "Ridge",
        "random_forest": "Random\nForest",
        "gradient_boosting": "Gradient\nBoosting",
    }
    fig, ax = plt.subplots(figsize=(11, 5.5))
    positions = range(len(methods))
    width = 0.25
    colors = {"A": "#4c78a8", "B": "#f58518", "C": "#54a24b"}
    for offset, variant in enumerate(variants):
        values = [
            validation.loc[
                validation["variant"].eq(variant) & validation["method"].eq(method),
                "mae_bikes_per_hour",
            ].iloc[0]
            for method in methods
        ]
        bars = ax.bar(
            [position + (offset - 1) * width for position in positions],
            values,
            width,
            label=f"{variant}: "
            + {"A": "V2 publiée", "B": "coupure corrigée", "C": "coupure + baselines"}[variant],
            color=colors[variant],
        )
        ax.bar_label(bars, fmt="%.1f", padding=2, fontsize=8)
    ax.set_xticks(list(positions), [labels[method] for method in methods])
    ax.set_title("V2.1 A/B/C — moyenne des MAE sur trois fenêtres de validation")
    ax.set_xlabel("Méthode")
    ax.set_ylabel("MAE (passages détectés par heure)")
    ax.grid(axis="y", alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(V21_FIGURES / "figure_01_abc_validation.png", dpi=180)
    plt.close(fig)

    test = scores.loc[scores["split"].eq("test")].copy()
    fig, ax = plt.subplots(figsize=(11, 5.5))
    for offset, variant in enumerate(variants):
        values = [
            test.loc[
                test["variant"].eq(variant) & test["method"].eq(method),
                "mae_bikes_per_hour",
            ].iloc[0]
            for method in methods
        ]
        bars = ax.bar(
            [position + (offset - 1) * width for position in positions],
            values,
            width,
            label=f"{variant}: "
            + {"A": "V2 publiée", "B": "coupure corrigée", "C": "coupure + baselines"}[variant],
            color=colors[variant],
        )
        ax.bar_label(bars, fmt="%.1f", padding=2, fontsize=8)
    ax.set_xticks(list(positions), [labels[method] for method in methods])
    ax.set_title("V2.1 A/B/C — trimestre juillet-septembre 2026 réexaminé")
    ax.set_xlabel("Méthode")
    ax.set_ylabel("MAE observée sur la période (passages par heure)")
    ax.grid(axis="y", alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(V21_FIGURES / "figure_02_abc_test.png", dpi=180)
    plt.close(fig)

    metadata = pd.read_csv(V21_RESULTS / "window_cutoff_metadata.csv")
    first = metadata.iloc[0]
    fig, ax = plt.subplots(figsize=(7, 4.5))
    bars = ax.bar(
        ["A: règle par date", "B/C: origin 18:00"],
        [first["n_train_late_after_origin_A"], 0],
        color=["#e45756", "#54a24b"],
    )
    ax.bar_label(bars, fmt="%.0f", padding=3)
    ax.set_title("Heures d'entraînement postérieures au premier origin\nFenêtre du 1er juillet 2025")
    ax.set_ylabel("Observations non disponibles à 18:00")
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(V21_FIGURES / "figure_03_training_cutoff.png", dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", choices=["v1", "v2", "v21"], default="v2")
    args = parser.parse_args()
    if args.version == "v1":
        FIGURES = V1_FIGURES
        RESULTS = V1_RESULTS
        FIGURES.mkdir(parents=True, exist_ok=True)
        raw = load_normalized(ROOT / "data" / "processed" / "modeling_table.csv.gz")
        predictions = pd.read_csv(RESULTS / "predictions_final.csv.gz", compression="infer")
        scores = pd.read_csv(RESULTS / "score_table.csv")
        selected = (RESULTS / "selected_model.txt").read_text(encoding="utf-8").strip()
        figure_weekly_profile(raw)
        figure_model_mae(scores)
        print(f"example_day={figure_example_day(predictions, selected)}")
    elif args.version == "v2":
        make_v2_figures()
    else:
        make_v21_figures()
