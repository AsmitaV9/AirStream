import html

from .config import ROOT

SECTIONS = {
    "Recent runs": "SELECT run_id, mode, source, status, dbt_status, rows_fetched, rows_changed, "
                   "to_char(started_at,'YYYY-MM-DD HH24:MI') AS started, "
                   "round(extract(epoch FROM finished_at-started_at)::numeric,1) AS seconds, error "
                   "FROM ops.pipeline_runs ORDER BY run_id DESC LIMIT 15",
    "Checkpoints": "SELECT source, city_name, loaded_through FROM ops.checkpoints JOIN raw.cities USING (city_id) "
                   "ORDER BY 1,2",
    "Data coverage": "SELECT source, count(*) AS hourly_rows, min(observed_at)::date AS first, "
                     "max(observed_at)::date AS last FROM raw.air_quality_hourly GROUP BY 1",
    "Quality issues (last 15 runs)": "SELECT run_id, check_name, severity, sum(issue_count) AS issues FROM ops.dq_results "
                                     "WHERE run_id > (SELECT coalesce(max(run_id),0)-15 FROM ops.pipeline_runs) "
                                     "GROUP BY 1,2,3 HAVING sum(issue_count)>0 ORDER BY 1 DESC,2",
}


def build(conn, path=ROOT / "reports" / "status.html"):
    parts = ["<!doctype html><meta charset='utf-8'><title>AirStream status</title><style>body{font-family:sans-serif;"
             "margin:2rem}table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:4px 8px}</style>"
             "<h1>AirStream status</h1><p>Rows with source <b>fixture</b> are synthetic. "
             "<b>open-meteo</b> rows are modelled CAMS data via Open-Meteo.com, not station measurements.</p>"]
    for title, sql in SECTIONS.items():
        cur = conn.execute(sql)
        head = "".join(f"<th>{d.name}</th>" for d in cur.description)
        body = "".join("<tr>" + "".join(f"<td>{html.escape('' if v is None else str(v))}</td>" for v in r) + "</tr>"
                       for r in cur.fetchall())
        parts.append(f"<h2>{title}</h2><table><tr>{head}</tr>{body}</table>")
    path.parent.mkdir(exist_ok=True)
    path.write_text("".join(parts), encoding="utf-8")
    return path
