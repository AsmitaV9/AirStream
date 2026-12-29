from contextlib import contextmanager

import psycopg

from .config import CITIES, ROOT


def connect(url):
    return psycopg.connect(url, autocommit=True)


LOCK_ID = 727001


class PipelineBusy(RuntimeError):
    pass


@contextmanager
def pipeline_lock(conn):
    """One writer per database. Session advisory locks nest, and PostgreSQL frees them if we crash."""
    if not conn.execute("SELECT pg_try_advisory_lock(%s)", (LOCK_ID,)).fetchone()[0]:
        raise PipelineBusy("another pipeline run is in progress")
    try:
        yield
    finally:
        conn.execute("SELECT pg_advisory_unlock(%s)", (LOCK_ID,))


def migrate(conn):
    """Apply each sql/migrations file once, in order, inside a transaction."""
    conn.execute("CREATE SCHEMA IF NOT EXISTS ops")
    conn.execute("CREATE TABLE IF NOT EXISTS ops.schema_migrations "
                 "(version text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())")
    done = {r[0] for r in conn.execute("SELECT version FROM ops.schema_migrations")}
    applied = []
    for path in sorted((ROOT / "sql" / "migrations").glob("*.sql")):
        if path.name not in done:
            with conn.transaction():
                conn.execute(path.read_text(encoding="utf-8"))
                conn.execute("INSERT INTO ops.schema_migrations (version) VALUES (%s)", (path.name,))
            applied.append(path.name)
    with conn.cursor() as cur:
        cur.executemany("INSERT INTO raw.cities VALUES (%s,%s,%s,%s,%s) ON CONFLICT (city_id) DO NOTHING", CITIES)
    return applied
