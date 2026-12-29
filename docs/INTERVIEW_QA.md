# Interview questions and answers
1. **What does the pipeline do?** Extracts hourly pollutant data, loads it to raw tables, transforms it with dbt into a warehouse.
2. **ETL or ELT?** Mainly ELT: Python validates and loads; dbt transforms inside PostgreSQL.
3. **What is idempotency here?** Rerunning the same window leaves the same rows, using a primary key and upsert.
4. **Why `IS DISTINCT FROM`?** It compares nulls correctly and avoids rewriting unchanged rows.
5. **What is a checkpoint?** The last date loaded per source and city, committed with the data in one transaction.
6. **Why overlap two days?** Sources can revise recent values; the upsert makes rereading safe.
7. **What is backfill?** Loading a chosen past range, in chunks. It does not move the checkpoint, so it cannot hide a gap.
8. **Which errors are retried?** Timeouts, connection errors, 429, 5xx and unreadable JSON. Other 4xx are not.
9. **Why exponential backoff?** It gives a struggling service time and avoids hammering it.
10. **One city fails?** Others commit; the run is `partial`; the failed city resumes from its checkpoint.
11. **How are schema changes detected?** Required fields, array lengths, units and types are checked before loading. New fields only warn.
12. **Why keep invalid values?** For audit. They are flagged and excluded from aggregates.
13. **Grain of the fact table?** One source, city, UTC hour and pollutant.
14. **Why long format?** A pollutant dimension and uniform queries; the cost is six times more rows.
15. **How does incremental dbt work?** It picks rows with a newer `updated_at` and uses delete+insert on the grain.
16. **Why UTC storage and IST dates?** UTC is unambiguous; business days are Indian local days.
17. **Why mark complete days?** An average of a few hours is not comparable with a full day; 18 hours is the threshold.
18. **How do you prevent concurrent runs?** A PostgreSQL advisory lock.
19. **Why not Kafka or Spark?** Daily batches of this size do not need streaming or distributed compute.
20. **Why is Airflow optional?** One daily job does not justify its resource use on an 8 GB laptop.
21. **How would you scale?** Partition facts by month, bulk load with COPY, parallelise cities within API limits, move to managed orchestration.
22. **How is it tested offline?** A deterministic fixture and a fake HTTP session; integration tests use a real database.
23. **What is data leakage in the forecasting extension?** Using future information as a feature. Split by time; lags use only past days.
24. **Biggest limitation?** Data are model estimates, and live ingestion and Windows execution need verification.
25. **Why are row counts not enough for completeness?** 24 rows can all be null. Each pollutant needs 18 valid hours.
26. **What was the sliding-window bug?** With no checkpoint, each run recomputed "last 7 days", so failed early days dropped out. The first required day is now stored before fetching.
27. **What if a gap never fills?** The checkpoint waits, the window grows, and an operator can record an `accept-gap` decision.
28. **Why lock around dbt too?** Concurrent builds, or loading during a build, can give inconsistent marts or conflicts.
29. **What happens to the lock after a crash?** PostgreSQL releases session advisory locks when the connection ends.
30. **Can readers see mid-run data?** The lock only serialises writers. The dashboard may briefly show ingestion status ahead of the marts.
31. **Why Streamlit?** A small Python dashboard with no separate front end.
32. **How is the dashboard tested?** Query tests on PostgreSQL and Streamlit's AppTest, which runs the script without a browser.
33. **How do you stop synthetic data being read as real?** Source is part of every key, views show one source, and exports carry a label.
