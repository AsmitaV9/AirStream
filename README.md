# AirStream: Automated Air Quality Data Pipeline and Analytics Warehouse

Hourly air-quality ingestion for 8 Indian cities (including Pune) into PostgreSQL, modelled with dbt,
with a Streamlit dashboard. **Version 1.1**

![Dashboard showing synthetic data](docs/screenshots/overview.png)
![Trends, synthetic data](docs/screenshots/trends.png)

![Architecture](docs/architecture.png)

## Data honesty
| Label | Meaning |
|---|---|
| `fixture` | **Synthetic**, generated offline. All test and demo results here use it. |
| `open-meteo` | CAMS **model** estimates via [Open-Meteo.com](https://open-meteo.com/), not ground-station readings. CC BY 4.0, free tier for non-commercial use. |

**Live ingestion has not been run against the real API** (the build environment had no access). The client follows
the published response format and is tested with a fake HTTP session. Verify it first on your machine.
Attribution: data from CAMS (Copernicus Atmosphere Monitoring Service) and Open-Meteo.com.

## Windows 11 setup (no Docker)
1. Install Python 3.12 and PostgreSQL 16 or later (native installers). Remember the postgres password.
2. In PowerShell, in the project folder:

       powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
       & "C:\Program Files\PostgreSQL\16\bin\psql.exe" -U postgres -f scripts\create_db.sql
       notepad .env
       .\.venv\Scripts\Activate.ps1
       python -m airstream init
       python -m airstream run --fixture          # offline demo (pip install needs internet once)
       pytest -v
       streamlit run dashboard\app.py              # http://localhost:8501, Ctrl+C to stop

3. Real data:

       python -m airstream run --city Pune        # first try
       python -m airstream run                    # all cities
       python -m airstream backfill --start 2026-10-01 --end 2026-10-31

4. See results: open `reports\status.html`; run files in `sql\analytics\` with `psql -f`.

Upgrading from 1.0: keep your `.env`, rerun `pip install -r requirements.txt`, then `python -m airstream init`.
Version 1.0 could move a checkpoint past incomplete data, so backfill the period you care about once.

## Dashboard
Overview KPIs, city comparison, trends, data quality, run history with errors, freshness and CSV export.
Pick one data source at a time: synthetic and modelled rows are never mixed. It only reads from the database,
listens on localhost, and caches for 60 seconds (use **Refresh data** after a run).

## Commands
| Command | Purpose |
|---|---|
| `init` | apply migrations |
| `run` | incremental load, dbt build and tests, report |
| `backfill --start D [--end D]` | load history; does not move checkpoints |
| `schedule --every-hours 24` | foreground loop |
| `accept-gap --city C --source S --through D` | give up on data the source never supplies (recorded) |
| `report`, `dbt-docs` | status page; generate dbt documentation |
| `python scripts\export_features.py` | ML feature table to CSV (Pandas) |

Options for load commands: `--fixture`, `--city NAME` (repeatable), `--skip-dbt`.
Daily scheduling: `powershell -ExecutionPolicy Bypass -File scripts\schedule_task.ps1`.
View dbt docs: `python -m http.server -d dbt\target 8080`, then http://localhost:8080.

## Design
- **Layers:** `raw` (JSON audit and typed hourly table), `staging` (long format, validity flag), `analytics`
  (dim_city, dim_date, dim_pollutant, hourly fact, daily aggregate, ML features), `ops` (runs, checkpoints, quality).
- **Idempotent:** key (source, city, hour); rows update only when a value changes. A missing value in a later
  response does not erase an earlier one.
- **Validation:** timestamps must be exact UTC hours, inside the requested dates, unique and ordered,
  otherwise the response is rejected.
- **Completeness:** a day needs all 24 timestamps and at least 18 valid readings for every pollutant.
  Checkpoints never pass an incomplete day; the first required day is saved before the first fetch.
  If a gap is permanent, later data still loads, and you can acknowledge it with `accept-gap`.
- **One writer:** an advisory lock covers ingestion, dbt and reporting. A second run exits with code 2.
  The dashboard can be open during a run.
- **Incremental:** reloads a 2-day overlap from each city's checkpoint; dbt processes rows by `updated_at`.
  A first run loads 7 days. Only complete UTC days up to yesterday are requested.
- **Failures:** timeouts, backoff retries for 429/5xx/network, one transaction per city chunk (31 days),
  and one city's failure leaves others intact.

## Troubleshooting
| Problem | Fix |
|---|---|
| `py -3.12` not found | Install Python 3.12 from python.org |
| Activate.ps1 blocked | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, or use `.\.venv\Scripts\python.exe` |
| password authentication failed | `.env` must match `create_db.sql`; URL-encode characters such as `@` or `#` |
| connection refused | Start the postgresql service in `services.msc`; check the port |
| tests skipped | set `TEST_DATABASE_URL` in `.env` |
| `dbt_failed` status | run `python -m airstream run --fixture` and read the dbt output |
| dashboard says warehouse not built | run `python -m airstream run --fixture` |
| port 8501 busy | `streamlit run dashboard\app.py --server.port 8502` |
| another run in progress | wait for it, or close the stuck Python process |

Tests **wipe** the `_test` database only. Never point `TEST_DATABASE_URL` at data you need.
