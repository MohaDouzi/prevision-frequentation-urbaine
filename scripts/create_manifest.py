#!/usr/bin/env python3
"""Create a source manifest with extraction metadata and SHA-256 fingerprints."""

from pathlib import Path
import argparse
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--extracted-at", required=True)
    args = parser.parse_args()
    entries = [
        {
            "name": "Seattle Fremont Bridge combined counter",
            "url": "https://data.seattle.gov/resource/65db-xm6k.json",
            "metadata_url": "https://data.seattle.gov/api/views/65db-xm6k",
            "license": "PUBLIC_DOMAIN",
            "attribution": "City of Seattle",
            "period": "2024-01-01 through 2026-09-30, local hourly slots",
            "file": "data/raw/seattle_counter_2024-01-01_2026-09-30.json",
            "sha256": sha256(ROOT / "data/raw/seattle_counter_2024-01-01_2026-09-30.json"),
            "transformation": "Kept the floating local date and combined count, converted counts to numeric, and retained every source row. V2 maps only unambiguous America/Los_Angeles local times to UTC; nonexistent and ambiguous DST rows remain flagged instead of being shifted.",
        },
        {
            "name": "Open-Meteo historical hourly weather",
            "url": "https://archive-api.open-meteo.com/v1/archive",
            "metadata_url": "https://open-meteo.com/en/data-licenses",
            "license": "CC BY 4.0 / Open-Meteo terms",
            "attribution": "Open-Meteo; model data attribution is included in the upstream terms",
            "period": "2024-01-01 through 2026-09-30, API response explicitly requested in UTC",
            "file": "data/raw/open_meteo_utc_2024-01-01_2026-09-30.json",
            "sha256": sha256(ROOT / "data/raw/open_meteo_utc_2024-01-01_2026-09-30.json"),
            "transformation": "The API response is requested with timezone=UTC and joined on timestamp_utc. The archive has valid times but no forecast issuance timestamp, so no weather value is used as a next-day feature.",
            "legacy_snapshot": {
                "file": "data/raw/open_meteo_2024-01-01_2026-09-30.json",
                "sha256": sha256(ROOT / "data/raw/open_meteo_2024-01-01_2026-09-30.json"),
                "note": "V1/V2 historical snapshot requested with America/Los_Angeles; retained for historical traceability but not used for V2.1 UTC alignment.",
            },
        },
        {
            "name": "US holiday calendar",
            "url": "https://pypi.org/project/holidays/",
            "metadata_url": "https://github.com/vacanza/python-holidays",
            "license": "MIT (software package)",
            "attribution": "Python holidays package, version pinned in requirements.txt",
            "period": "2024-2026",
            "file": "Generated in src/freq_urb/features.py",
            "sha256": None,
            "transformation": "US federal holiday flag generated deterministically from the pinned package; no private calendar data.",
        },
    ]
    manifest = {
        "project": "prevision-frequentation-urbaine",
        "extracted_at": args.extracted_at,
        "timezone": "America/Los_Angeles",
        "sources": entries,
        "v1_reference_commit": "6931d5453a3d058c71561d9b2e87eb01d51ff325",
        "v2_protocol": {
            "decision_timezone": "America/Los_Angeles",
            "decision_local_time": "18:00",
            "target": "All hourly slots of the next local calendar day",
            "forecast_origin": "D-1 18:00 local for every slot of target date D",
            "counter_availability_assumption": "The interval [17:00,18:00) is usable at 18:00. This simulates an operational sensor stream; the published Seattle history itself is refreshed monthly.",
            "utc_join_rule": "Valid source local timestamps are converted to UTC before joins. No nonexistent or ambiguous local timestamp is shifted or merged.",
            "future_weather": "Excluded. Open-Meteo archive rows do not expose a forecast issuance time that can be compared with the 18:00 origin.",
            "weather_alignment": "V2.1 uses the UTC-requested snapshot for audit joins; the earlier local-time snapshot remains under legacy_snapshot.",
            "validation_windows": [
                ["validation_2025_q3", "2025-07-01", "2025-09-30"],
                ["validation_2026_q1", "2026-01-01", "2026-03-31"],
                ["validation_2026_q2", "2026-04-01", "2026-06-30"],
            ],
            "test_window": ["test_2026_q3_reexamined", "2026-07-01", "2026-09-30"],
            "processed_snapshot": "data/processed/v2_modeling_table.csv.gz",
            "prediction_snapshot": "results/v2/predictions_final.csv.gz",
        },
        "v21_protocol": {
            "label": "V2.1 A/B/C controlled comparison",
            "A": "Published V2; original date-based training cutoff and V2 features",
            "B": "Measurement-end training cutoff at the first forecast origin; original V2 features",
            "C": "Same corrected cutoff and same B/C rows, with baseline_last_week and baseline_four_week_mean added to ML features",
            "same_rows_rule": "B and C use identical training rows and identical evaluation rows in every validation and test window",
            "training_boundary_check": "For each window, interval end <= first forecast origin in UTC; the 17:00-18:00 interval is admitted and the 18:00-19:00 interval is excluded.",
            "results": "results/v2_1/abc_scores_by_window.csv",
            "predictions": "results/v2_1/predictions_bc.csv.gz",
        },
        "published_snapshot_note": "The raw counter response, both weather snapshots and their SHA-256 hashes are committed. Re-downloading today may produce a different upstream snapshot; V1, V2 and V2.1 scores are reproducible from their versioned prediction files without any download or retraining.",
    }
    target = ROOT / "sources" / "manifest.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(target)
