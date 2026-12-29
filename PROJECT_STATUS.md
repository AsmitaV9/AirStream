# PROJECT_STATUS (v1.1)

## Verified on Linux (Python 3.12, PostgreSQL 16, synthetic data)
See docs/TEST_RESULTS.md. Pipeline, dbt, reliability fixes, 1.0 upgrade migration, dashboard (automated tests
and screenshots in headless Chromium).

## Not verified
Successful live API call; Windows 11; 8 GB memory use; PowerShell scripts; Task Scheduler; GitHub Actions;
Airflow DAG; manual clicking of CSV download buttons.

## Pending
1. Run on Windows and pytest. 2. Live run for Pune, then backfill. 3. Push to GitHub, confirm CI.
4. Replace screenshots with your own. 5. Optional: alerts, forecasting.

## Notes
Never present fixture values as measurements. Tests wipe the _test database.
