#!/usr/bin/env python3
"""Run the final configured training, selection, and test evaluation."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from freq_urb.pipeline import run_experiment  # noqa: E402


if __name__ == "__main__":
    _, scores, selected = run_experiment()
    print(scores.to_string(index=False))
    print(f"selected_model={selected}")
