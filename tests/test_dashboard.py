"""Queries against real PostgreSQL, and the app executed with Streamlit's test harness."""
import io

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from airstream import db, pipeline, queries
from airstream.__main__ import dbt
from airstream.config import ROOT
from airstream.sources import FixtureSource

APP = str(ROOT / "dashboard" / "app.py")


class OtherSource(FixtureSource):
    """Stands in for live rows (stored as open-meteo) to prove the sources never mix. Values are synthetic."""
    name = "open-meteo"


@pytest.fixture
def warehouse(database, monkeypatch):
    url, conn = database
    pipeline.run(conn, FixtureSource(), cities=["Pune", "Delhi"])
    pipeline.run(conn, OtherSource(), cities=["Pune"])
    assert dbt(url) == 0
    monkeypatch.setenv("DATABASE_URL", url)
    import streamlit
    streamlit.cache_data.clear()
    return url, conn


def run_app():
    app = AppTest.from_file(APP, default_timeout=60).run()
    assert not app.exception, app.exception
    return app


def test_queries_keep_sources_separate(warehouse):
    _, conn = warehouse
    first, last = queries.date_bounds(conn, "fixture")
    both = ["Pune", "Delhi"]
    fixture = queries.daily(conn, "fixture", both, "pm2_5", first, last)
    live = queries.daily(conn, "open-meteo", both, "pm2_5", first, last)
    assert set(fixture.city) == {"Pune", "Delhi"} and set(live.city) == {"Pune"}
    assert fixture.valid_hours.sum() == 2 * 7 * 24
    assert set(queries.comparison(fixture).city) == {"Pune", "Delhi"}
    assert set(queries.runs(conn, "fixture").run_id) != set(queries.runs(conn, "open-meteo").run_id)
    assert len(queries.freshness(conn, "fixture", both)) == 2


def test_csv_is_labelled_and_safe():
    data = pd.DataFrame({"error": ["=HYPERLINK(1)"]})
    out = pd.read_csv(io.BytesIO(queries.to_csv(data, "fixture")), encoding="utf-8-sig")
    assert out.data_source[0] == "SYNTHETIC fixture" and out.error[0].startswith("'=")


def test_app_renders_and_filters(warehouse):
    app = run_app()
    assert app.radio(key="source").value == "open-meteo"
    app.radio(key="source").set_value("fixture").run()
    assert not app.exception
    assert "SYNTHETIC" in app.warning[0].value
    assert [m.label for m in app.metric][1] == "Highest hourly value"
    app.selectbox(key="pollutant").set_value("ozone").run()
    assert not app.exception
    app.multiselect(key="cities").set_value([]).run()
    assert not app.exception and any("at least one city" in i.value for i in app.info)


def test_app_explains_missing_warehouse(database, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", database[0])
    import streamlit
    streamlit.cache_data.clear()
    assert "not built" in run_app().warning[0].value


def test_upgrade_from_v1_keeps_data_and_sets_anchor(database):
    url, conn = database
    conn.execute("DROP SCHEMA raw, ops CASCADE")
    conn.execute("CREATE SCHEMA ops")
    conn.execute("CREATE TABLE ops.schema_migrations (version text PRIMARY KEY, applied_at timestamptz DEFAULT now())")
    for name in ["001_init.sql", "002_ops.sql"]:
        conn.execute((ROOT / "sql" / "migrations" / name).read_text(encoding="utf-8"))
        conn.execute("INSERT INTO ops.schema_migrations (version) VALUES (%s)", (name,))
    conn.execute("INSERT INTO raw.cities VALUES (1,'Pune','Maharashtra',18.5,73.8)")
    conn.execute("INSERT INTO raw.air_quality_hourly (source, city_id, observed_at) "
                 "VALUES ('fixture', 1, '2026-01-05 00:00+00')")
    assert db.migrate(conn) == ["003_reliability.sql"]
    assert str(conn.execute("SELECT first_required FROM ops.load_anchors").fetchone()[0]) == "2026-01-05"
