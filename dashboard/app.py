"""AirStream dashboard:  streamlit run dashboard/app.py"""
import sys
from datetime import timedelta
from pathlib import Path

import psycopg
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from airstream import queries as q  # noqa: E402
from airstream.config import CITIES, POLLUTANTS, database_url  # noqa: E402

LABELS = {"pm2_5": "PM2.5", "pm10": "PM10", "carbon_monoxide": "Carbon monoxide",
          "nitrogen_dioxide": "Nitrogen dioxide", "sulphur_dioxide": "Sulphur dioxide", "ozone": "Ozone"}
SOURCE_LABELS = {"open-meteo": "Open-Meteo (modelled)", "fixture": "Fixture (synthetic)"}

st.set_page_config(page_title="AirStream", layout="wide")


@st.cache_data(ttl=60, show_spinner=False)
def load(url, name, *args):
    with psycopg.connect(url, autocommit=True, connect_timeout=5) as conn:
        conn.execute("SET default_transaction_read_only = on")
        return getattr(q, name)(conn, *args)


def table(data, source, name):
    if data.empty:
        st.info("Nothing to show for this selection.")
        return
    st.dataframe(data, hide_index=True)
    st.download_button("Download CSV", q.to_csv(data, source), f"airstream_{name}_{source}.csv",
                       "text/csv", key=name)


def main():
    st.title("AirStream")
    url = database_url()
    try:
        available = load(url, "sources")
    except psycopg.OperationalError:
        st.error("Cannot connect to PostgreSQL. Check that the service is running and .env is correct.")
        return
    except (psycopg.errors.UndefinedTable, psycopg.errors.InvalidSchemaName):
        st.warning("The warehouse is not built yet. Run: python -m airstream run --fixture")
        return
    if not available:
        st.warning("The warehouse is empty. Run: python -m airstream run --fixture")
        return

    with st.sidebar:
        st.header("Filters")
        ordered = sorted(available, key=lambda s: s != "open-meteo")
        source = st.radio("Data source", ordered, format_func=SOURCE_LABELS.get, key="source")
        names = [c[1] for c in CITIES]
        cities = st.multiselect("Cities", names, default=names, key="cities")
        pollutant = st.selectbox("Pollutant", ["pm2_5"] + [p for p in POLLUTANTS if p != "pm2_5"],
                                 format_func=LABELS.get, key="pollutant")
        first, last = load(url, "date_bounds", source)
        # the newest IST date is partial (loads end on a complete UTC day), so it is not selected by default
        end = max(first, last - timedelta(days=1))
        picked = st.date_input("Dates (IST)", (max(first, end - timedelta(days=29)), end),
                               min_value=first, max_value=last, key=f"dates_{source}")
        if st.button("Refresh data"):
            st.cache_data.clear()
            st.rerun()

    if source == "fixture":
        st.warning("SYNTHETIC fixture data. These are not real air-quality measurements.")
    else:
        st.info("CAMS model estimates via Open-Meteo.com (CC BY 4.0), not monitoring-station readings.")
    if not cities:
        st.info("Select at least one city.")
        return
    if len(picked) != 2:
        st.info("Select an end date.")
        return

    data = load(url, "daily", source, cities, pollutant, *picked)
    overview, compare, trends, dq, history, fresh = st.tabs(
        ["Overview", "City comparison", "Trends", "Data quality", "Pipeline runs", "Freshness"])
    label = f"{LABELS[pollutant]} (µg/m³)"

    with overview:
        if data.empty or data.valid_hours.sum() == 0:
            st.info("No valid readings for this selection.")
        else:
            summary = q.comparison(data)
            limit = load(url, "guideline", pollutant)
            expected = len(cities) * ((picked[1] - picked[0]).days + 1) * 24
            a, b, c, d = st.columns(4)
            a.metric(f"Average {label}", f"{(data.average * data.valid_hours).sum() / data.valid_hours.sum():.1f}")
            b.metric("Highest hourly value", f"{data.maximum.max():.1f}")
            c.metric("Valid hour coverage", f"{data.valid_hours.sum() / expected:.1%}")
            above = "n/a" if limit is None else int((data[data.complete].average > limit).sum())
            d.metric("City-days above WHO 24h level", above)
            st.caption(f"Highest average in this selection: {summary.iloc[0].city}. "
                       "City-days count complete days only.")
            table(data.round(2), source, "daily")

    with compare:
        if not data.empty:
            summary = q.comparison(data)
            st.bar_chart(summary.set_index("city")["average"], y_label=label)
            table(summary.round(2), source, "city_comparison")

    with trends:
        if not data.empty:
            # incomplete days are left as gaps instead of being averaged from a few hours
            wide = data.assign(average=data.average.where(data.complete)).pivot(
                index="date", columns="city", values="average")
            st.line_chart(wide, y_label=label)
            st.caption("Daily averages. Days with fewer than 18 valid hours are not plotted.")
            table(data.round(2), source, "trends")

    with dq:
        st.caption("Issues recorded per batch in the last 50 runs of this source. The date filter does not apply. "
                   "Overlapping reloads can count the same day again.")
        issues = load(url, "quality", source, cities)
        if not issues.empty:
            st.bar_chart(issues.groupby("check_name")["issues"].sum())
        table(issues, source, "quality")

    with history:
        runs = load(url, "runs", source)
        failed = runs[~runs.status.isin(["success", "running"])]
        a, b, c = st.columns(3)
        a.metric("Runs shown", len(runs))
        b.metric("Successful", int((runs.status == "success").sum()))
        c.metric("Failed or partial", len(failed))
        table(runs, source, "runs")
        for row in failed.head(5).itertuples():
            with st.expander(f"Run {row.run_id}: {row.status}"):
                st.text(row.error or "No ingestion error recorded. If dbt failed, see the terminal output.")

    with fresh:
        state = load(url, "freshness", source, cities)
        never = state[state.checkpoint.isna()]
        behind = state[state.days_behind > 1]
        if len(never):
            st.info("No incremental checkpoint yet (backfill does not set one): " + ", ".join(never.city))
        if len(behind):
            st.warning("Checkpoint is behind: " + ", ".join(behind.city))
        if not len(never) and not len(behind):
            st.success("All selected cities are loaded to within one day.")
        table(state, source, "freshness")


main()
