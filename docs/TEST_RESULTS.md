# Test results, v1.1 (actual output)

Run from a freshly extracted copy with a new virtual environment.
Ubuntu 24.04, Python 3.12.3, PostgreSQL 16. Data: synthetic.

```
dbt-core==1.12.8
dbt-postgres==1.11.0
pandas==3.1.2
psycopg==3.3.11
pytest==9.2.0
streamlit==1.69.0
```
## pytest -v
```
tests/test_dashboard.py::test_queries_keep_sources_separate PASSED       [  2%]
tests/test_dashboard.py::test_csv_is_labelled_and_safe PASSED            [  4%]
tests/test_dashboard.py::test_app_renders_and_filters PASSED             [  6%]
tests/test_dashboard.py::test_app_explains_missing_warehouse PASSED      [  9%]
tests/test_dashboard.py::test_upgrade_from_v1_keeps_data_and_sets_anchor PASSED [ 11%]
tests/test_integration.py::test_load_is_idempotent_and_incremental PASSED [ 13%]
tests/test_integration.py::test_one_city_failure_keeps_others_and_recovers PASSED [ 16%]
tests/test_integration.py::test_backfill_leaves_checkpoint_alone PASSED  [ 18%]
tests/test_integration.py::test_dbt_build_revisions_and_queries PASSED   [ 20%]
tests/test_integration.py::test_status_report PASSED                     [ 23%]
tests/test_integration.py::test_empty_data_does_not_advance_checkpoint PASSED [ 25%]
tests/test_integration.py::test_truncated_response_stops_at_last_complete_day PASSED [ 27%]
tests/test_integration.py::test_schedule_loop_runs_again_after_a_failure PASSED [ 30%]
tests/test_integration.py::test_mostly_missing_days_are_not_complete PASSED [ 32%]
tests/test_integration.py::test_failed_first_load_is_not_skipped_later PASSED [ 34%]
tests/test_integration.py::test_accept_gap_is_explicit_and_recorded PASSED [ 37%]
tests/test_integration.py::test_lock_covers_dbt_and_report PASSED        [ 39%]
tests/test_unit.py::test_retries_timeout_and_server_error_then_succeeds PASSED [ 41%]
tests/test_unit.py::test_honours_retry_after PASSED                      [ 44%]
tests/test_unit.py::test_client_error_is_not_retried PASSED              [ 46%]
tests/test_unit.py::test_gives_up_after_limit PASSED                     [ 48%]
tests/test_unit.py::test_fixture_is_deterministic PASSED                 [ 51%]
tests/test_unit.py::test_schema_changes_are_rejected[<lambda>0] PASSED   [ 53%]
tests/test_unit.py::test_schema_changes_are_rejected[<lambda>1] PASSED   [ 55%]
tests/test_unit.py::test_schema_changes_are_rejected[<lambda>2] PASSED   [ 58%]
tests/test_unit.py::test_schema_changes_are_rejected[<lambda>3] PASSED   [ 60%]
tests/test_unit.py::test_schema_changes_are_rejected[<lambda>4] PASSED   [ 62%]
tests/test_unit.py::test_schema_changes_are_rejected[<lambda>5] PASSED   [ 65%]
tests/test_unit.py::test_quality_counts PASSED                           [ 67%]
tests/test_unit.py::test_chunks_cover_range_without_overlap PASSED       [ 69%]
tests/test_unit.py::test_both_micro_symbols_are_accepted PASSED          [ 72%]
tests/test_unit.py::test_bad_timestamps_are_rejected[2026-01-01T00:30] PASSED [ 74%]
tests/test_unit.py::test_bad_timestamps_are_rejected[2026-01-02T00:00] PASSED [ 76%]
tests/test_unit.py::test_bad_timestamps_are_rejected[2025-12-31T23:00] PASSED [ 79%]
tests/test_unit.py::test_bad_timestamps_are_rejected[2026-01-01T00:00+05:30] PASSED [ 81%]
tests/test_unit.py::test_bad_timestamps_are_rejected[2026-01-01 00:00] PASSED [ 83%]
tests/test_unit.py::test_bad_timestamps_are_rejected[2026-01-01T24:00] PASSED [ 86%]
tests/test_unit.py::test_bad_timestamps_are_rejected[None] PASSED        [ 88%]
tests/test_unit.py::test_duplicate_or_unordered_timestamps_are_rejected[0] PASSED [ 90%]
tests/test_unit.py::test_duplicate_or_unordered_timestamps_are_rejected[2] PASSED [ 93%]
tests/test_unit.py::test_day_needs_18_valid_hours_per_pollutant[6-True] PASSED [ 95%]
tests/test_unit.py::test_day_needs_18_valid_hours_per_pollutant[7-False] PASSED [ 97%]
tests/test_unit.py::test_missing_expected_hours_are_counted PASSED       [100%]
============================= 43 passed in 24.80s ==============================
```
## Pipeline run with dbt build
```
{'run_id': 3, 'status': 'success', 'fetched': 384, 'changed': 0, 'errors': []}
09:34:04  Done. PASS=24 WARN=0 ERROR=0 SKIP=0 NO-OP=0 REUSED=0 TOTAL=24
```
Dashboard server health endpoint: ok. Screenshots in docs/screenshots were taken in headless Chromium.

Not run: successful live API call, Windows 11, 8 GB memory check, PowerShell scripts, Task Scheduler, GitHub Actions, Airflow, manual CSV button clicks.
