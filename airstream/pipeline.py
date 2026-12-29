"""Extract and load: chunked, checkpointed, idempotent, one transaction per city chunk."""
import hashlib
import json
import logging
from datetime import date, datetime, timedelta, timezone

from psycopg.types.json import Jsonb

from .config import CITIES, POLLUTANTS
from .db import pipeline_lock
from .quality import check_rows, incomplete_days
from .sources import parse

log = logging.getLogger("airstream")
CHUNK_DAYS, OVERLAP_DAYS, FIRST_LOAD_DAYS = 31, 2, 7

COLS = ", ".join(POLLUTANTS)
UPSERT = f"""
INSERT INTO raw.air_quality_hourly AS t (source, city_id, observed_at, {COLS})
VALUES (%s, %s, %s, {", ".join(["%s"] * len(POLLUTANTS))})
ON CONFLICT (source, city_id, observed_at) DO UPDATE
SET {", ".join(f"{p} = COALESCE(EXCLUDED.{p}, t.{p})" for p in POLLUTANTS)}, updated_at = now()
WHERE ({", ".join(f"t.{p}" for p in POLLUTANTS)}) IS DISTINCT FROM
      ({", ".join(f"COALESCE(EXCLUDED.{p}, t.{p})" for p in POLLUTANTS)})
"""


def yesterday() -> date:
    """Last complete UTC day, so forecast hours are never stored as history."""
    return datetime.now(timezone.utc).date() - timedelta(days=1)


def chunks(start: date, end: date, size: int = CHUNK_DAYS):
    while start <= end:
        stop = min(start + timedelta(days=size - 1), end)
        yield start, stop
        start = stop + timedelta(days=1)


def complete_through(rows, start: date, end: date):
    """Last day of the unbroken run of complete days beginning at start, or None."""
    bad = incomplete_days(rows, start, end)
    if not bad:
        return end
    return bad[0] - timedelta(days=1) if bad[0] > start else None


def first_day_to_load(conn, source_name, city_id, end):
    """Incremental start. The first required day is saved before fetching, so failures cannot slide it."""
    conn.execute("INSERT INTO ops.load_anchors (source, city_id, first_required) VALUES (%s,%s,%s) "
                 "ON CONFLICT DO NOTHING", (source_name, city_id, end - timedelta(days=FIRST_LOAD_DAYS - 1)))
    anchor, loaded = conn.execute(
        "SELECT a.first_required, c.loaded_through FROM ops.load_anchors a "
        "LEFT JOIN ops.checkpoints c USING (source, city_id) WHERE a.source=%s AND a.city_id=%s",
        (source_name, city_id)).fetchone()
    first = anchor if loaded is None else max(anchor, loaded - timedelta(days=OVERLAP_DAYS - 1))
    return min(first, end)


def accept_gap(conn, source_name, city_id, through):
    """Operator decision to stop waiting for data the source will never provide. Recorded in history."""
    if through > yesterday():
        raise ValueError("date must be yesterday (UTC) or earlier")
    with pipeline_lock(conn), conn.transaction():
        conn.execute("INSERT INTO ops.checkpoints AS c (source, city_id, loaded_through) VALUES (%s,%s,%s) "
                     "ON CONFLICT (source, city_id) DO UPDATE SET updated_at=now(), "
                     "loaded_through=GREATEST(c.loaded_through, EXCLUDED.loaded_through)",
                     (source_name, city_id, through))
        conn.execute("INSERT INTO ops.pipeline_runs (mode, source, finished_at, status, error) "
                     "VALUES ('accept-gap', %s, now(), 'success', %s)",
                     (source_name, f"gap accepted for city {city_id} through {through}"))


def load_chunk(conn, run_id, source, city, start, end, advance_checkpoint):
    payload = source.fetch(city, start, end)
    rows = parse(payload, start, end)
    if not rows:
        raise ValueError("source returned no rows")
    stable = {k: payload[k] for k in ("hourly", "hourly_units")}
    digest = hashlib.sha256(json.dumps(stable, sort_keys=True).encode()).hexdigest()
    with conn.transaction():
        conn.execute("INSERT INTO raw.api_responses (source, city_id, start_date, end_date, payload_hash, payload) "
                     "VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                     (source.name, city[0], start, end, digest, Jsonb(payload)))
        with conn.cursor() as cur:
            cur.executemany(UPSERT, [(source.name, city[0], *r) for r in rows])
            changed = max(cur.rowcount, 0)
            cur.executemany("INSERT INTO ops.dq_results VALUES (%s,%s,%s,%s,%s)",
                            [(run_id, name, city[0], n, sev) for name, n, sev in check_rows(rows, start, end)])
        good = complete_through(rows, start, end)
        if advance_checkpoint and good:
            conn.execute("INSERT INTO ops.checkpoints AS c (source, city_id, loaded_through) VALUES (%s,%s,%s) "
                         "ON CONFLICT (source, city_id) DO UPDATE SET updated_at = now(), "
                         "loaded_through = GREATEST(c.loaded_through, EXCLUDED.loaded_through)",
                         (source.name, city[0], good))
    return len(rows), changed, good == end


def run(conn, source, mode="incremental", start=None, end=None, cities=None):
    end = end or yesterday()
    if end > yesterday():
        raise ValueError("end date must be yesterday (UTC) or earlier")
    if mode == "backfill" and (start is None or start > end):
        raise ValueError("backfill needs a start date on or before the end date")
    with pipeline_lock(conn):
        conn.execute("UPDATE ops.pipeline_runs SET status='abandoned', finished_at=now() WHERE status='running'")
        conn.execute("UPDATE ops.pipeline_runs SET dbt_status='abandoned' WHERE dbt_status='running'")
        run_id = conn.execute("INSERT INTO ops.pipeline_runs (mode, source) VALUES (%s,%s) RETURNING run_id",
                              (mode, source.name)).fetchone()[0]
        fetched = changed = 0
        errors, selected = [], [c for c in CITIES if not cities or c[1] in cities]
        for city in selected:
            try:
                first = first_day_to_load(conn, source.name, city[0], end) if mode == "incremental" else start
                advance, gaps = mode == "incremental", []
                for a, b in chunks(first, end):
                    n, c, complete = load_chunk(conn, run_id, source, city, a, b, advance)
                    if not complete:  # keep loading, but never move the checkpoint past a gap
                        advance = False
                        gaps.append(f"{a}..{b}")
                    fetched, changed = fetched + n, changed + c
                    log.info("%s %s..%s fetched=%d changed=%d", city[1], a, b, n, c)
                if gaps:
                    raise ValueError(f"incomplete data in {', '.join(gaps)}")
            except Exception as exc:  # one city failing must not stop the others
                log.error("%s failed: %s", city[1], exc)
                errors.append(f"{city[1]}: {exc}")
        status = "success" if not errors else "partial" if fetched else "failed"
        conn.execute("UPDATE ops.pipeline_runs SET finished_at=now(), status=%s, rows_fetched=%s, "
                     "rows_changed=%s, error=%s WHERE run_id=%s",
                     (status, fetched, changed, "; ".join(errors)[:2000] or None, run_id))
        return {"run_id": run_id, "status": status, "fetched": fetched, "changed": changed, "errors": errors}
