"""Export the ML feature table to CSV with Pandas:  python scripts/export_features.py"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from airstream import db
from airstream.config import ROOT, database_url

with db.connect(database_url()) as conn:
    cur = conn.execute("SELECT * FROM analytics.ml_pm25_features ORDER BY source, city_id, date_day")
    frame = pd.DataFrame(cur.fetchall(), columns=[d.name for d in cur.description])
path = ROOT / "reports" / "ml_features.csv"
frame.to_csv(path, index=False)
print(f"{len(frame)} rows -> {path}")
