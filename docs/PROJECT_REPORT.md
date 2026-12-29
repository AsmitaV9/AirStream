---
title: "AirStream"
subtitle: "Automated Air Quality Data Pipeline and Analytics Warehouse (version 1.1)"
---

# Abstract
AirStream collects hourly air-quality estimates for eight Indian cities, validates them, stores them in PostgreSQL, models them with dbt and presents them in a dashboard. The emphasis is reliable, repeatable loading. All results shown here use synthetic data.

# Problem statement
Recurring data loads fail in quiet ways: missing hours, empty responses, duplicate rows and overlapping runs. A pipeline must detect these and recover without losing or inventing data.

# Objectives
1. Load hourly data incrementally and idempotently.
2. Never treat incomplete data as complete.
3. Provide tested dimensional tables for analysis.
4. Make pipeline health visible.

# Target users and importance
Students, analysts and developers studying urban air quality. Trustworthy trends depend on knowing what is missing. This is not a health advisory service.

# Technologies
- **Python, requests:** ingestion and validation.
- **PostgreSQL:** raw, operational and analytics storage.
- **dbt Core:** transformation, tests, documentation.
- **Streamlit, Pandas:** dashboard and exports.
- **Pytest, GitHub Actions:** testing (the CI workflow has not been run).
- **Task Scheduler or Python loop:** scheduling; Airflow optional.

# Architecture
![](docs/architecture.png){width=6in}

# Methodology
For each city the pipeline determines the first day needed, fetches up to 31 days at a time, rejects malformed responses, upserts hourly rows and records quality counts. The checkpoint advances only through unbroken complete days (24 timestamps, at least 18 valid readings per pollutant). dbt then builds the warehouse. One database lock covers the whole run.

# Data model
- **fact_air_quality_hourly:** one row per source, city, UTC hour and pollutant.
- **dim_city, dim_date, dim_pollutant:** descriptive dimensions.
- **agg_city_daily:** daily statistics by India date.
- **ml_pm25_features:** lagged PM2.5 values for future forecasting.
- **ops tables:** runs, load anchors, checkpoints, quality results.

# Dashboard
![](docs/screenshots/overview.png){width=6in}

![](docs/screenshots/trends.png){width=6in}

![](docs/screenshots/freshness.png){width=6in}

# Testing
| Area | What is checked |
|---|---|
| Ingestion | retries, timeouts, schema and timestamp rejection |
| Loading | reruns, revisions, backfill, partial failure |
| Completeness | sparse, empty and truncated data; failed first load |
| Concurrency | second run blocked during dbt and reporting |
| Warehouse | dbt tests and analytical queries |
| Dashboard | source separation, filters, empty states, CSV labels |

# Limitations
- No successful live API call has been made from the build environment.
- Data are CAMS model estimates, not station readings.
- Windows, Task Scheduler, GitHub Actions and Airflow have not been run.
- A permanent gap needs a manual decision. A later missing value does not erase a stored one.
- Single machine; no alerting; no performance benchmark.

# Future scope
Compare with station data, add alerts, partition large tables and train a next-day PM2.5 model, evaluated on later time periods against a naive baseline.

# References
- Open-Meteo Air Quality API documentation, open-meteo.com
- Copernicus Atmosphere Monitoring Service (CAMS)
- PostgreSQL, dbt and Streamlit documentation
- WHO global air quality guidelines, 2021
