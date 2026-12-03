"""Versioned configuration for the published experiment."""

from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
RESULTS = ROOT / "results"
FIGURES = ROOT / "figures"
V1_RESULTS = RESULTS / "v1"
V2_RESULTS = RESULTS / "v2"
V1_FIGURES = FIGURES / "v1"
V2_FIGURES = FIGURES / "v2"
V21_RESULTS = RESULTS / "v2_1"
V21_FIGURES = FIGURES / "v2_1"


@dataclass(frozen=True)
class ExperimentConfig:
    start_date: str = "2024-01-01"
    end_date: str = "2026-09-30"
    train_end: str = "2025-12-31"
    validation_start: str = "2026-01-01"
    validation_end: str = "2026-06-30"
    test_start: str = "2026-07-01"
    test_end: str = "2026-09-30"
    random_state: int = 42
    target_column: str = "count_bikes_per_hour"
    timezone: str = "America/Los_Angeles"


CONFIG = ExperimentConfig()


@dataclass(frozen=True)
class V2ExperimentConfig:
    """Available-at-18:00 protocol for next-day hourly forecasts."""

    data_start_date: str = "2024-01-01"
    data_end_date: str = "2026-09-30"
    timezone: str = "America/Los_Angeles"
    decision_hour_local: int = 18
    decision_minute_local: int = 0
    counter_interval_hours: int = 1
    # The historical endpoint is published monthly. In the backtest we model
    # a live counter feed whose hourly value becomes usable at interval end;
    # the manifest documents this as an operational assumption.
    counter_availability: str = "interval_end"
    history_days_for_four_week_mean: int = 28
    validation_windows: tuple[tuple[str, str, str], ...] = (
        ("validation_2025_q3", "2025-07-01", "2025-09-30"),
        ("validation_2026_q1", "2026-01-01", "2026-03-31"),
        ("validation_2026_q2", "2026-04-01", "2026-06-30"),
    )
    test_name: str = "test_2026_q3_reexamined"
    test_start: str = "2026-07-01"
    test_end: str = "2026-09-30"
    random_state: int = 42
    weather_features_enabled: bool = False
    weather_exclusion_reason: str = (
        "Open-Meteo archive rows have valid time but no forecast issuance timestamp; "
        "they cannot establish that tomorrow's weather was known by 18:00."
    )


V2_CONFIG = V2ExperimentConfig()


@dataclass(frozen=True)
class V21ExperimentConfig:
    """Controlled V2.1 comparison: A, B and C."""

    timezone: str = "America/Los_Angeles"
    decision_hour_local: int = 18
    random_state: int = 42
    test_start: str = "2026-07-01"
    test_end: str = "2026-09-30"
    test_name: str = "test_2026_q3_reexamined"
    validation_windows: tuple[tuple[str, str, str], ...] = V2_CONFIG.validation_windows
    baseline_feature_names: tuple[str, ...] = (
        "baseline_last_week",
        "baseline_four_week_mean",
    )


V21_CONFIG = V21ExperimentConfig()
