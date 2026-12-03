-- Query used by scripts/prepare_data.py to materialize the clean hourly source table.
-- Feature engineering that depends on prior observations is intentionally kept
-- in Python (src/freq_urb/features.py) so the no-future-information rule is
-- visible and unit-tested in one place.

DROP TABLE IF EXISTS hourly_observations;

CREATE TABLE hourly_observations AS
SELECT
    site,
    timestamp_local,
    count_bikes_per_hour,
    count_nb,
    count_sb,
    temperature_c,
    precipitation_mm,
    wind_speed_kmh
FROM source_observations
WHERE timestamp_local IS NOT NULL
  AND count_bikes_per_hour IS NOT NULL
ORDER BY timestamp_local;

CREATE INDEX IF NOT EXISTS idx_hourly_observations_timestamp
    ON hourly_observations(timestamp_local);
