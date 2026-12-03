"""Versioned configuration for the published experiment."""

from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
RESULTS = ROOT / "results"
FIGURES = ROOT / "figures"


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
