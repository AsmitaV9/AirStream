"""Real PostgreSQL and real dbt; data comes from the synthetic fixture."""
from datetime import timedelta

import pytest

from airstream import db, pipeline, report
from airstream.__main__ import dbt
from airstream.config import CITIES, ROOT
from airstream.sources import FixtureSource, SourceError

END = pipeline.yesterday()
TWO = ["Pune", "Mumbai"]


def one(conn, sql):
    return conn.execute(sql).fetchone()[0]


class Flaky(FixtureSource):
    def fetch(self, city, start, end):
        if city[1] == "Mumbai":
            raise SourceError("simulated outage")
        return super().fetch(city, start, end)


class Revised(FixtureSource):
    value = 999.0

    def fetch(self, city, start, end):
        data = super().fetch(city, start, end)
        data["hourly"]["pm2_5"][-1] = self.value
        return data


def test_load_is_idempotent_and_incremental(database):
    _, conn = database
    first = pipeline.run(conn, FixtureSource(), cities=TWO)
    assert first["status"] == "success" and first["changed"] == 2 * 7 * 24
    second = pipeline.run(conn, FixtureSource(), cities=TWO)
    assert second["fetched"] == 2 * 2 * 24 and second["changed"] == 0
    assert one(conn, "SELECT count(*) FROM raw.air_quality_hourly") == 2 * 7 * 24


def test_one_city_failure_keeps_others_and_recovers(database):
    _, conn = database
    result = pipeline.run(conn, Flaky(), cities=TWO)
    assert result["status"] == "partial"
    assert one(conn, "SELECT count(*) FROM ops.checkpoints") == 1
    assert pipeline.run(conn, FixtureSource(), cities=TWO)["status"] == "success"
    assert one(conn, "SELECT count(*) FROM ops.checkpoints") == 2


def test_backfill_leaves_checkpoint_alone(database):
    _, conn = database
    pipeline.run(conn, FixtureSource(), cities=["Pune"])
    before = one(conn, "SELECT loaded_through FROM ops.checkpoints")
    result = pipeline.run(conn, FixtureSource(), "backfill", END - timedelta(days=69), END, ["Pune"])
    assert result["status"] == "success" and result["fetched"] == 70 * 24
    assert one(conn, "SELECT loaded_through FROM ops.checkpoints") == before
    assert one(conn, "SELECT count(*) FROM raw.air_quality_hourly") == 70 * 24


def test_dbt_build_revisions_and_queries(database):
    url, conn = database
    pipeline.run(conn, FixtureSource(), "backfill", END - timedelta(days=13), END)
    assert dbt(url) == 0
    count = "SELECT count(*) FROM analytics.fact_air_quality_hourly"
    assert one(conn, count) == len(CITIES) * 14 * 24 * 6
    # a source revision must update the fact without adding rows, and invalid values get flagged
    for value, valid in [(999.0, True), (-5.0, False)]:
        source = Revised()
        source.value = value
        assert pipeline.run(conn, source, "backfill", END, END, ["Pune"])["changed"] == 1
        assert dbt(url) == 0
        assert one(conn, count) == len(CITIES) * 14 * 24 * 6
        row = conn.execute("SELECT value, is_valid FROM analytics.fact_air_quality_hourly WHERE city_id=1 "
                           "AND pollutant_code='pm2_5' ORDER BY observed_at DESC LIMIT 1").fetchone()
        assert row == (value, valid)
    for path in sorted((ROOT / "sql" / "analytics").glob("*.sql")):
        assert conn.execute(path.read_text(encoding="utf-8")).fetchall(), path.name
    assert one(conn, "SELECT count(*) FROM analytics.ml_pm25_features WHERE target_pm25_next_day IS NOT NULL") > 0


def test_status_report(database, tmp_path):
    _, conn = database
    pipeline.run(conn, FixtureSource(), cities=["Pune"])
    text = report.build(conn, tmp_path / "status.html").read_text(encoding="utf-8")
    assert "Recent runs" in text and "success" in text


class AllNull(FixtureSource):
    def fetch(self, city, start, end):
        data = super().fetch(city, start, end)
        for name in data["hourly_units"]:
            data["hourly"][name] = [None] * len(data["hourly"]["time"])
        return data


class Truncated(FixtureSource):
    def fetch(self, city, start, end):
        data = super().fetch(city, start, end)
        data["hourly"] = {k: v[:36] for k, v in data["hourly"].items()}  # one and a half days
        return data


def test_empty_data_does_not_advance_checkpoint(database):
    _, conn = database
    result = pipeline.run(conn, AllNull(), cities=["Pune"])
    assert result["status"] != "success"
    assert one(conn, "SELECT count(*) FROM ops.checkpoints") == 0


def test_truncated_response_stops_at_last_complete_day(database):
    _, conn = database
    result = pipeline.run(conn, Truncated(), cities=["Pune"])
    assert result["status"] == "partial"
    assert one(conn, "SELECT loaded_through FROM ops.checkpoints") == END - timedelta(days=6)
    assert pipeline.run(conn, FixtureSource(), cities=["Pune"])["status"] == "success"
    assert one(conn, "SELECT loaded_through FROM ops.checkpoints") == END


def test_schedule_loop_runs_again_after_a_failure(database, monkeypatch):
    from airstream import __main__ as cli
    url, _ = database
    calls, sleeps = [], []

    def fake_execute(*args):
        calls.append(1)
        raise RuntimeError("boom")

    def fake_sleep(seconds):
        sleeps.append(seconds)
        if len(sleeps) == 2:
            raise KeyboardInterrupt

    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setattr(cli, "execute", fake_execute)
    monkeypatch.setattr(cli.time, "sleep", fake_sleep)
    try:
        cli.main(["schedule", "--every-hours", "1"])
    except KeyboardInterrupt:
        pass
    assert len(calls) == 2 and sleeps == [3600, 3600]


class Down(FixtureSource):
    def fetch(self, city, start, end):
        raise SourceError("simulated outage")


class Sparse(FixtureSource):
    def fetch(self, city, start, end):
        data = super().fetch(city, start, end)
        for name in data["hourly_units"]:
            data["hourly"][name] = [v if i % 24 == 0 else None for i, v in enumerate(data["hourly"][name])]
        return data


def test_mostly_missing_days_are_not_complete(database):
    _, conn = database
    assert pipeline.run(conn, Sparse(), cities=["Pune"])["status"] == "partial"
    assert one(conn, "SELECT count(*) FROM ops.checkpoints") == 0


def test_failed_first_load_is_not_skipped_later(database):
    _, conn = database
    pipeline.run(conn, Down(), cities=["Pune"], end=END - timedelta(days=3))
    assert pipeline.run(conn, FixtureSource(), cities=["Pune"], end=END)["status"] == "success"
    assert one(conn, "SELECT min(observed_at AT TIME ZONE 'UTC')::date FROM raw.air_quality_hourly") \
        == END - timedelta(days=9)


def test_accept_gap_is_explicit_and_recorded(database):
    _, conn = database
    pipeline.accept_gap(conn, "fixture", 1, END - timedelta(days=2))
    assert one(conn, "SELECT mode FROM ops.pipeline_runs") == "accept-gap"
    assert one(conn, "SELECT loaded_through FROM ops.checkpoints") == END - timedelta(days=2)


def test_lock_covers_dbt_and_report(database, monkeypatch):
    from airstream import __main__ as cli
    url, conn = database
    seen = []

    def check_locked(*args, **kwargs):
        with db.connect(url) as other, pytest.raises(db.PipelineBusy):
            pipeline.run(other, FixtureSource(), cities=["Pune"])
        seen.append(1)
        return 0

    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setattr(cli, "dbt", check_locked)
    monkeypatch.setattr(cli.report, "build", check_locked)
    assert cli.main(["run", "--fixture", "--city", "Pune"]) == 0
    assert len(seen) == 2
    assert one(conn, "SELECT dbt_status FROM ops.pipeline_runs") == "success"
    assert pipeline.run(conn, FixtureSource(), cities=["Pune"])["status"] == "success"  # lock released
