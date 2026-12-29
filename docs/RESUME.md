# Resume bullets (functionality verified on Linux with synthetic data)
**AirStream: Air Quality Data Pipeline** | Python, SQL, PostgreSQL, dbt, Pytest
- Built an incremental, idempotent ELT pipeline for 8 cities and 6 pollutants with checkpoints, backfill,
  retries and per-city failure isolation.
- Modelled a PostgreSQL warehouse with dbt (hourly fact, city, date and pollutant dimensions, daily
  aggregates) including uniqueness, relationship and reconciliation tests.
- Hardened reliability with strict timestamp validation, completeness-gated checkpoints and an advisory lock
  across ingestion, transformation and reporting.
- Built a Streamlit dashboard for city trends, data quality, run history, freshness and CSV export.
- Wrote 43 Pytest tests, including PostgreSQL integration tests for reruns, source revisions and outages.

Add "ingests live data from the Open-Meteo API" only after your live run succeeds, "CI with GitHub Actions"
only after it passes, and Windows scheduling only after the task runs.
Keywords: ETL/ELT, data pipeline, data warehouse, dimensional modelling, dbt, PostgreSQL, data quality, REST API.
