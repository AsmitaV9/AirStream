"""No network and no database. The API is replaced with a fake session."""
from datetime import date

import pytest
import requests

from airstream.config import CITIES
from airstream.pipeline import chunks
from airstream.quality import check_rows, incomplete_days
from airstream.sources import FixtureSource, OpenMeteoSource, SchemaError, SourceError, parse

PUNE, DAY = CITIES[0], date(2026, 1, 1)


def payload():
    return FixtureSource().fetch(PUNE, DAY, DAY)


class Response:
    def __init__(self, status, body=None, headers=None):
        self.status_code, self.body, self.headers, self.text = status, body, headers or {}, "error"

    def json(self):
        return self.body


class Session:
    def __init__(self, *outcomes):
        self.outcomes, self.calls = list(outcomes), []

    def get(self, url, params, timeout):
        self.calls.append((params, timeout))
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def source(*outcomes):
    waits = []
    session = Session(*outcomes)
    return OpenMeteoSource(session=session, sleep=waits.append), session, waits


def test_retries_timeout_and_server_error_then_succeeds():
    s, session, waits = source(requests.Timeout(), Response(503), Response(200, payload()))
    assert s.fetch(PUNE, DAY, DAY)["hourly"]["time"]
    assert len(session.calls) == 3 and waits == [1, 2]
    assert session.calls[0][1] == (5, 30)


def test_honours_retry_after():
    s, _, waits = source(Response(429, headers={"Retry-After": "7"}), Response(200, payload()))
    s.fetch(PUNE, DAY, DAY)
    assert waits == [7]


def test_client_error_is_not_retried():
    s, session, _ = source(Response(400))
    with pytest.raises(SourceError):
        s.fetch(PUNE, DAY, DAY)
    assert len(session.calls) == 1


def test_gives_up_after_limit():
    s, session, _ = source(*[requests.ConnectionError()] * 4)
    with pytest.raises(SourceError, match="gave up"):
        s.fetch(PUNE, DAY, DAY)
    assert len(session.calls) == 4


def test_fixture_is_deterministic():
    assert payload() == payload()
    assert len(parse(payload(), DAY, DAY)) == 24


@pytest.mark.parametrize("damage", [
    lambda p: p["hourly"].pop("ozone"),
    lambda p: p["hourly"]["pm10"].pop(),
    lambda p: p["hourly_units"].update(pm10="ppm"),
    lambda p: p["hourly"]["pm10"].__setitem__(0, "high"),
    lambda p: p.pop("hourly"),
    lambda p: p.update(utc_offset_seconds=19800),
])
def test_schema_changes_are_rejected(damage):
    p = payload()
    damage(p)
    with pytest.raises(SchemaError):
        parse(p, DAY, DAY)


def test_quality_counts():
    rows = parse(payload(), DAY, DAY)
    rows[0] = (rows[0][0], None, -1, *rows[0][3:])
    rows.append(rows[1])
    found = {name: n for name, n, _ in check_rows(rows, DAY, DAY)}
    assert found["missing_values"] == 1
    assert found["invalid_readings"] == 1
    assert found["duplicate_timestamps"] == 1
    assert found["missing_hours"] == 0


def test_chunks_cover_range_without_overlap():
    parts = list(chunks(date(2026, 1, 1), date(2026, 3, 5)))
    assert sum((b - a).days + 1 for a, b in parts) == 64
    assert parts[0][1] < parts[1][0]


def test_both_micro_symbols_are_accepted():
    p = payload()
    p["hourly_units"] = {k: "\u00b5g/m\u00b3" for k in p["hourly_units"]}
    assert len(parse(p, DAY, DAY)) == 24


@pytest.mark.parametrize("bad", ["2026-01-01T00:30", "2026-01-02T00:00", "2025-12-31T23:00",
                                 "2026-01-01T00:00+05:30", "2026-01-01 00:00", "2026-01-01T24:00", None])
def test_bad_timestamps_are_rejected(bad):
    p = payload()
    p["hourly"]["time"][0] = bad
    with pytest.raises(SchemaError):
        parse(p, DAY, DAY)


@pytest.mark.parametrize("index", [0, 2])
def test_duplicate_or_unordered_timestamps_are_rejected(index):
    p = payload()
    p["hourly"]["time"][1] = p["hourly"]["time"][index]
    with pytest.raises(SchemaError):
        parse(p, DAY, DAY)


@pytest.mark.parametrize("missing, complete", [(6, True), (7, False)])
def test_day_needs_18_valid_hours_per_pollutant(missing, complete):
    p = payload()
    p["hourly"]["ozone"][:missing] = [None, -1, 99999] + [None] * (missing - 3)
    assert (incomplete_days(parse(p, DAY, DAY), DAY, DAY) == []) is complete


def test_missing_expected_hours_are_counted():
    found = {name: n for name, n, _ in check_rows(parse(payload(), DAY, DAY), DAY, date(2026, 1, 2))}
    assert found["missing_hours"] == 24 and found["incomplete_days"] == 1
