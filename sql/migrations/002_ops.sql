CREATE TABLE ops.pipeline_runs (
  run_id bigserial PRIMARY KEY, mode text NOT NULL, source text NOT NULL,
  started_at timestamptz NOT NULL DEFAULT now(), finished_at timestamptz,
  status text NOT NULL DEFAULT 'running', rows_fetched int NOT NULL DEFAULT 0,
  rows_changed int NOT NULL DEFAULT 0, error text);
CREATE TABLE ops.checkpoints (
  source text NOT NULL, city_id int NOT NULL REFERENCES raw.cities, loaded_through date NOT NULL,
  updated_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY (source, city_id));
CREATE TABLE ops.dq_results (
  run_id bigint NOT NULL REFERENCES ops.pipeline_runs, check_name text NOT NULL,
  city_id int NOT NULL, issue_count int NOT NULL, severity text NOT NULL);
