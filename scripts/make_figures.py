#!/usr/bin/env python3
"""Create the final figures from the published extract and predictions."""

from pathlib import Path
import sys

import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from freq_urb.config import CONFIG, FIGURES, RESULTS  # noqa: E402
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


if __name__ == "__main__":
    FIGURES.mkdir(parents=True, exist_ok=True)
    raw = load_normalized(ROOT / "data" / "processed" / "modeling_table.csv.gz")
    predictions = pd.read_csv(RESULTS / "predictions_final.csv.gz", compression="infer")
    scores = pd.read_csv(RESULTS / "score_table.csv")
    selected = (RESULTS / "selected_model.txt").read_text(encoding="utf-8").strip()
    figure_weekly_profile(raw)
    figure_model_mae(scores)
    print(f"example_day={figure_example_day(predictions, selected)}")
