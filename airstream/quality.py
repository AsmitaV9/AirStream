"""Per-batch checks. Bad values stay in raw for audit; dbt flags them as invalid."""
from datetime import date, timedelta

from .config import POLLUTANTS

# Sanity ceilings in μg/m³ for catching corrupt data. They are engineering choices, not health limits.
MAX_VALID = {"pm10": 5000, "pm2_5": 3000, "carbon_monoxide": 100000,
             "nitrogen_dioxide": 2000, "sulphur_dioxide": 3000, "ozone": 1500}


MIN_VALID_HOURS = 18  # per pollutant per UTC day (75%), matching the dbt daily mart


def is_valid(pollutant, value):
    return value is not None and 0 <= value <= MAX_VALID[pollutant]


def incomplete_days(rows, start: date, end: date):
    """Days lacking any of 24 hours, or with too few valid readings for any pollutant."""
    by_day = {}
    for row in rows:
        by_day.setdefault(row[0][:10], {})[row[0]] = row[1:]
    bad, day = [], start
    while day <= end:
        hours = by_day.get(day.isoformat(), {})
        if len(hours) != 24 or any(sum(is_valid(p, v[i]) for v in hours.values()) < MIN_VALID_HOURS
                                   for i, p in enumerate(POLLUTANTS)):
            bad.append(day)
        day += timedelta(days=1)
    return bad


def check_rows(rows, start: date, end: date):
    missing = sum(v is None for r in rows for v in r[1:])
    invalid = sum(v is not None and not 0 <= v <= MAX_VALID[p]
                  for r in rows for p, v in zip(POLLUTANTS, r[1:]))
    times = [r[0] for r in rows]
    expected = ((end - start).days + 1) * 24
    i10, i25 = POLLUTANTS.index("pm10") + 1, POLLUTANTS.index("pm2_5") + 1
    inconsistent = sum(r[i10] is not None and r[i25] is not None and r[i25] > r[i10] for r in rows)
    return [("missing_values", missing, "warn"), ("invalid_readings", invalid, "warn"),
            ("duplicate_timestamps", len(times) - len(set(times)), "warn"),
            ("missing_hours", expected - len({t for t in times if start.isoformat() <= t[:10] <= end.isoformat()}), "warn"),
            ("incomplete_days", len(incomplete_days(rows, start, end)), "warn"),
            ("pm25_above_pm10", inconsistent, "info")]
