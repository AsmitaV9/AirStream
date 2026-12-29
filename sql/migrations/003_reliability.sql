CREATE TABLE ops.load_anchors (
  source text NOT NULL, city_id int NOT NULL REFERENCES raw.cities, first_required date NOT NULL,
  PRIMARY KEY (source, city_id));
-- Upgrading from 1.0: anchor at the earliest data already held.
INSERT INTO ops.load_anchors
SELECT source, city_id, min(observed_at AT TIME ZONE 'UTC')::date FROM raw.air_quality_hourly GROUP BY 1, 2;
ALTER TABLE ops.pipeline_runs ADD COLUMN dbt_status text NOT NULL DEFAULT 'not_run';
