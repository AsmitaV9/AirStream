"""Command line: python -m airstream <command>"""
import argparse
import logging
import subprocess
import sys
import time
from datetime import date
from logging.handlers import RotatingFileHandler

from . import db, pipeline, report
from .config import CITIES, ROOT, database_url, dbt_env
from .sources import FixtureSource, OpenMeteoSource


def setup_logging():
    (ROOT / "logs").mkdir(exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.StreamHandler(),
                                  RotatingFileHandler(ROOT / "logs" / "airstream.log", maxBytes=1_000_000,
                                                      backupCount=3, encoding="utf-8")])


def dbt(url, command="build", extra=()):
    args = [sys.executable, "-m", "dbt.cli.main", *command.split(), "--project-dir", str(ROOT / "dbt"),
            "--profiles-dir", str(ROOT / "dbt"), *extra]
    return subprocess.run(args, env=dbt_env(url)).returncode


def execute(url, args):
    """Ingest, transform and report while holding one lock."""
    source = FixtureSource() if args.fixture else OpenMeteoSource()
    with db.connect(url) as conn, db.pipeline_lock(conn):
        db.migrate(conn)
        result = pipeline.run(conn, source, args.command if args.command == "backfill" else "incremental",
                              getattr(args, "start", None), getattr(args, "end", None), args.city)
        print(result)
        code = 0 if result["status"] == "success" else 1
        if result["status"] != "failed" and not args.skip_dbt:
            def mark(state):
                conn.execute("UPDATE ops.pipeline_runs SET dbt_status=%s WHERE run_id=%s", (state, result["run_id"]))

            mark("running")
            try:
                ok = dbt(url) == 0
            except Exception:
                mark("failed")
                raise
            mark("success" if ok else "failed")
            if not ok:
                conn.execute("UPDATE ops.pipeline_runs SET status='dbt_failed' WHERE run_id=%s", (result["run_id"],))
                code = 1
        report.build(conn)
    return code


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")  # legacy Windows code pages cannot print every symbol
    parser = argparse.ArgumentParser(prog="airstream")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ["init", "report", "dbt-docs"]:
        sub.add_parser(name)
    for name in ["run", "backfill", "schedule"]:
        p = sub.add_parser(name)
        p.add_argument("--fixture", action="store_true", help="offline synthetic data")
        p.add_argument("--city", action="append", choices=[c[1] for c in CITIES])
        p.add_argument("--skip-dbt", action="store_true")
        if name == "backfill":
            p.add_argument("--start", type=date.fromisoformat, required=True)
            p.add_argument("--end", type=date.fromisoformat)
        if name == "schedule":
            p.add_argument("--every-hours", type=float, default=24)
    gap = sub.add_parser("accept-gap", help="move a checkpoint past data the source will never provide")
    gap.add_argument("--city", required=True, choices=[c[1] for c in CITIES])
    gap.add_argument("--source", required=True, choices=["open-meteo", "fixture"])
    gap.add_argument("--through", type=date.fromisoformat, required=True)
    args = parser.parse_args(argv)
    setup_logging()
    url = database_url()
    if args.command == "init":
        with db.connect(url) as conn, db.pipeline_lock(conn):
            print("applied:", db.migrate(conn))
        return 0
    if args.command == "report":
        with db.connect(url) as conn, db.pipeline_lock(conn):
            print(report.build(conn))
        return 0
    if args.command == "dbt-docs":
        with db.connect(url) as conn, db.pipeline_lock(conn):
            return dbt(url, "docs generate")
    if args.command == "accept-gap":
        with db.connect(url) as conn:
            city_id = next(c[0] for c in CITIES if c[1] == args.city)
            pipeline.accept_gap(conn, args.source, city_id, args.through)
        print(f"checkpoint for {args.city} ({args.source}) accepted through {args.through}")
        return 0
    if args.command == "schedule":
        while True:
            try:
                execute(url, args)
            except Exception:
                logging.getLogger("airstream").exception("scheduled run failed")
            time.sleep(args.every_hours * 3600)
    return execute(url, args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except db.PipelineBusy as busy:
        print(busy, file=sys.stderr)
        sys.exit(2)
