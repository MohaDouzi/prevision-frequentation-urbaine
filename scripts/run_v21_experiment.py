#!/usr/bin/env python3
"""Run the V2.1 A/B/C controlled comparison."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from freq_urb.pipeline import run_v21_experiment  # noqa: E402


if __name__ == "__main__":
    _, scores, selection = run_v21_experiment()
    print(scores.to_string(index=False))
    print(selection.to_string(index=False))
