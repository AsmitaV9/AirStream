"""Data sources: the live Open-Meteo API and a deterministic offline fixture."""
import hashlib
import logging
import math
import re
import time
import unicodedata
from datetime import date, datetime, timedelta

import requests

from .config import API_URL, POLLUTANTS, UNIT

log = logging.getLogger("airstream")
HOUR = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:00")


class SourceError(Exception):
    pass


class SchemaError(SourceError):
    pass


class OpenMeteoSource:
    name = "open-meteo"

    def __init__(self, session=None, retries=4, timeout=(5, 30), sleep=time.sleep):
        self.session, self.retries, self.timeout, self.sleep = session or requests.Session(), retries, timeout, sleep

    def fetch(self, city, start: date, end: date) -> dict:
        params = {"latitude": city[3], "longitude": city[4], "hourly": ",".join(POLLUTANTS),
                  "start_date": start.isoformat(), "end_date": end.isoformat(), "timezone": "GMT"}
        for attempt in range(1, self.retries + 1):
            wait = 2 ** (attempt - 1)
            try:
                response = self.session.get(API_URL, params=params, timeout=self.timeout)
                if response.status_code == 200:
                    return response.json()
                if response.status_code != 429 and response.status_code < 500:
                    raise SourceError(f"HTTP {response.status_code}: {response.text[:200]}")  # not retryable
                retry_after = response.headers.get("Retry-After", "")
                wait = min(int(retry_after), 60) if retry_after.isdigit() else wait
                problem = f"HTTP {response.status_code}"
            except (requests.Timeout, requests.ConnectionError, ValueError) as exc:
                problem = f"{type(exc).__name__}: {exc}"
            if attempt == self.retries:
                raise SourceError(f"gave up after {attempt} attempts: {problem}")
            log.warning("%s attempt %d failed (%s); retrying in %ss", city[1], attempt, problem, wait)
            self.sleep(wait)


class FixtureSource:
    """SYNTHETIC values in the API's response shape. Same inputs always give the same output."""
    name = "fixture"

    def fetch(self, city, start: date, end: date) -> dict:
        hours = int(((end - start).days + 1) * 24)
        first = datetime(start.year, start.month, start.day)
        times = [first + timedelta(hours=h) for h in range(hours)]
        base = {"pm10": 70, "pm2_5": 35, "carbon_monoxide": 500, "nitrogen_dioxide": 25,
                "sulphur_dioxide": 10, "ozone": 60}
        hourly = {"time": [t.strftime("%Y-%m-%dT%H:%M") for t in times]}
        for pollutant in POLLUTANTS:
            values = []
            for t in times:
                digest = hashlib.sha256(f"{city[0]}|{pollutant}|{t.isoformat()}".encode()).digest()
                noise = 0.85 + 0.3 * digest[0] / 255
                daily = 1 + 0.25 * math.sin(2 * math.pi * t.hour / 24)
                values.append(round(base[pollutant] * (1 + 0.08 * city[0]) * daily * noise, 1))
            hourly[pollutant] = values
        return {"timezone": "GMT", "utc_offset_seconds": 0, "hourly": hourly,
                "hourly_units": {p: UNIT for p in POLLUTANTS}}


def check_times(times, start: date, end: date):
    """Timestamps must be exact UTC hours, inside the requested dates, unique and ascending."""
    previous = ""
    for t in times:
        if not isinstance(t, str) or not HOUR.fullmatch(t):
            raise SchemaError(f"not an hourly UTC timestamp: {t!r}")
        try:
            day = datetime.strptime(t, "%Y-%m-%dT%H:%M").date()
        except ValueError as exc:
            raise SchemaError(f"impossible timestamp: {t!r}") from exc
        if not start <= day <= end:
            raise SchemaError(f"timestamp {t} is outside {start}..{end}")
        if t <= previous:
            raise SchemaError(f"duplicate or out-of-order timestamp: {t}")
        previous = t


def parse(payload: dict, start: date, end: date) -> list[tuple]:
    """Validate the response contract and return rows (timestamp, *pollutants)."""
    try:
        hourly, units = payload["hourly"], payload["hourly_units"]
        times = hourly["time"]
    except (KeyError, TypeError) as exc:
        raise SchemaError(f"missing section: {exc}") from exc
    if payload.get("utc_offset_seconds") != 0:
        raise SchemaError("timestamps are not UTC")
    check_times(times, start, end)
    for p in POLLUTANTS:
        if p not in hourly:
            raise SchemaError(f"missing variable {p}")
        if len(hourly[p]) != len(times):
            raise SchemaError(f"length mismatch for {p}")
        # NFKC treats the micro sign and the Greek letter mu as the same character
        if unicodedata.normalize("NFKC", str(units.get(p))) != unicodedata.normalize("NFKC", UNIT):
            raise SchemaError(f"unit for {p} is {units.get(p)!r}, expected {UNIT!r}")
        if any(v is not None and (isinstance(v, bool) or not isinstance(v, (int, float))) for v in hourly[p]):
            raise SchemaError(f"non-numeric value in {p}")
    extra = set(hourly) - set(POLLUTANTS) - {"time"}
    if extra:
        log.warning("unexpected new fields ignored: %s", sorted(extra))
    return [(t + "+00:00", *(hourly[p][i] for p in POLLUTANTS)) for i, t in enumerate(times)]
