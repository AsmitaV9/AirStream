"""Read-only queries behind the dashboard. Every query is restricted to ONE data source."""
import pandas as pd

from .quality import MIN_VALID_HOURS


def frame(conn, sql, params=None):
    cur = conn.execute(sql, params or {})
    return pd.DataFrame(cur.fetchall(), columns=[d.name for d in cur.description])


def sources(conn):
    return frame(conn, "SELECT DISTINCT source FROM analytics.fact_air_quality_hourly ORDER BY 1").source.tolist()


def date_bounds(conn, source):
    return conn.execute("SELECT min(date_day), max(date_day) FROM analytics.fact_air_quality_hourly "
                        "WHERE source=%s", (source,)).fetchone()


def daily(conn, source, cities, pollutant, start, end):
    """Built from the hourly fact so values always match the KPI cards."""
    return frame(conn, """
        SELECT c.city_name AS city, f.date_day AS date,
               (avg(f.value) FILTER (WHERE f.is_valid))::float8 AS average,
               max(f.value) FILTER (WHERE f.is_valid) AS maximum,
               count(*) FILTER (WHERE f.is_valid) AS valid_hours,
               count(*) FILTER (WHERE f.is_valid) >= %(min)s AS complete
        FROM analytics.fact_air_quality_hourly f JOIN analytics.dim_city c USING (city_id)
        WHERE f.source=%(source)s AND f.pollutant_code=%(pollutant)s AND c.city_name = ANY(%(cities)s)
          AND f.date_day BETWEEN %(start)s AND %(end)s
        GROUP BY 1, 2 ORDER BY 1, 2""",
                 {"source": source, "cities": cities, "pollutant": pollutant, "start": start, "end": end,
                  "min": MIN_VALID_HOURS})


def comparison(data):
    """Per-city summary of the daily frame, weighted by valid hours."""
    d = data.assign(total=data.average.fillna(0) * data.valid_hours)
    out = d.groupby("city").agg(total=("total", "sum"), maximum=("maximum", "max"),
                                valid_hours=("valid_hours", "sum"), complete_days=("complete", "sum"))
    out["average"] = out.total / out.valid_hours.where(out.valid_hours > 0)
    return out.drop(columns="total").reset_index().sort_values("average", ascending=False)


def guideline(conn, pollutant):
    value = conn.execute("SELECT who_24h_guideline FROM analytics.dim_pollutant WHERE pollutant_code=%s",
                         (pollutant,)).fetchone()[0]
    return None if value is None else float(value)


def quality(conn, source, cities, limit=50):
    """Checks recorded per loaded batch in the most recent runs (independent of the date filter)."""
    return frame(conn, """
        SELECT q.run_id, r.started_at, c.city_name AS city, q.check_name, q.severity,
               sum(q.issue_count)::int AS issues
        FROM ops.dq_results q JOIN ops.pipeline_runs r USING (run_id) JOIN raw.cities c USING (city_id)
        WHERE r.source=%(source)s AND c.city_name = ANY(%(cities)s) AND r.run_id IN (
              SELECT run_id FROM ops.pipeline_runs WHERE source=%(source)s ORDER BY run_id DESC LIMIT %(limit)s)
        GROUP BY 1, 2, 3, 4, 5 HAVING sum(q.issue_count) > 0 ORDER BY 1 DESC, 3, 4""",
                 {"source": source, "cities": cities, "limit": limit})


def runs(conn, source, limit=100):
    return frame(conn, """
        SELECT run_id, mode, status, dbt_status, started_at, finished_at,
               round(extract(epoch FROM finished_at - started_at)::numeric, 1)::float8 AS seconds,
               rows_fetched, rows_changed, error
        FROM ops.pipeline_runs WHERE source=%s ORDER BY run_id DESC LIMIT %s""", (source, limit))


def freshness(conn, source, cities):
    """Lag is measured in complete UTC days behind yesterday."""
    return frame(conn, """
        SELECT c.city_name AS city, max(r.observed_at) AS latest_hour_utc, k.loaded_through AS checkpoint,
               a.first_required,
               (now() AT TIME ZONE 'UTC')::date - 1 - k.loaded_through AS days_behind
        FROM raw.cities c
        LEFT JOIN raw.air_quality_hourly r ON r.city_id=c.city_id AND r.source=%(source)s
        LEFT JOIN ops.checkpoints k ON k.city_id=c.city_id AND k.source=%(source)s
        LEFT JOIN ops.load_anchors a ON a.city_id=c.city_id AND a.source=%(source)s
        WHERE c.city_name = ANY(%(cities)s)
        GROUP BY c.city_id, c.city_name, k.loaded_through, a.first_required ORDER BY c.city_id""",
                 {"source": source, "cities": cities})


def to_csv(data, source):
    """Exports always carry the data source so synthetic files cannot be mistaken for real ones."""
    out = data.copy()
    out.insert(0, "data_source", "SYNTHETIC fixture" if source == "fixture" else "Open-Meteo modelled (CAMS)")
    for col in out.select_dtypes(include=["object", "string"]):  # stop spreadsheet formula injection
        out[col] = out[col].map(lambda v: "'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@")) else v)
    return out.to_csv(index=False).encode("utf-8-sig")
