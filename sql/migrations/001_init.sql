CREATE SCHEMA IF NOT EXISTS raw;
CREATE TABLE raw.cities (
  city_id int PRIMARY KEY, city_name text NOT NULL UNIQUE, state text NOT NULL,
  latitude numeric(8,4) NOT NULL, longitude numeric(8,4) NOT NULL);
CREATE TABLE raw.api_responses (
  response_id bigserial PRIMARY KEY, source text NOT NULL, city_id int NOT NULL REFERENCES raw.cities,
  start_date date NOT NULL, end_date date NOT NULL, payload_hash text NOT NULL, payload jsonb NOT NULL,
  fetched_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (source, city_id, start_date, end_date, payload_hash));
CREATE TABLE raw.air_quality_hourly (
  source text NOT NULL, city_id int NOT NULL REFERENCES raw.cities, observed_at timestamptz NOT NULL,
  pm10 double precision, pm2_5 double precision, carbon_monoxide double precision,
  nitrogen_dioxide double precision, sulphur_dioxide double precision, ozone double precision,
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (source, city_id, observed_at));
CREATE INDEX ON raw.air_quality_hourly (updated_at);
