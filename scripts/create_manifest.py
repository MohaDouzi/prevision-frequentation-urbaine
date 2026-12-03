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
            "transformation": "Kept date and combined count, converted counts to numeric, sorted and de-duplicated local timestamps.",
        },
        {
            "name": "Open-Meteo historical hourly weather",
            "url": "https://archive-api.open-meteo.com/v1/archive",
            "metadata_url": "https://open-meteo.com/en/data-licenses",
            "license": "CC BY 4.0 / Open-Meteo terms",
            "attribution": "Open-Meteo; model data attribution is included in the upstream terms",
            "period": "2024-01-01 through 2026-09-30, America/Los_Angeles hourly slots",
            "file": "data/raw/open_meteo_2024-01-01_2026-09-30.json",
            "sha256": sha256(ROOT / "data/raw/open_meteo_2024-01-01_2026-09-30.json"),
            "transformation": "Joined on local timestamp; temperature, precipitation and wind are used only with a one-hour lag in features.",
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
        "published_snapshot_note": "The two raw API responses and their SHA-256 hashes are committed. Re-downloading today may produce a different upstream snapshot; the published score is reproducible from results/predictions_final.csv.gz without any download or retraining.",
    }
    target = ROOT / "sources" / "manifest.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(target)
