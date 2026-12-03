#!/usr/bin/env python3
"""Download the pinned public extracts used by the final experiment."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from freq_urb.pipeline import ensure_data  # noqa: E402


if __name__ == "__main__":
    print(ensure_data(force_download=True))
