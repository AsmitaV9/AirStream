import os
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parents[1]
API_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
POLLUTANTS = ["pm10", "pm2_5", "carbon_monoxide", "nitrogen_dioxide", "sulphur_dioxide", "ozone"]
UNIT = "μg/m³"
CITIES = [  # id, name, state, latitude, longitude
    (1, "Pune", "Maharashtra", 18.5204, 73.8567),
    (2, "Mumbai", "Maharashtra", 19.0760, 72.8777),
    (3, "Delhi", "Delhi", 28.6139, 77.2090),
    (4, "Bengaluru", "Karnataka", 12.9716, 77.5946),
    (5, "Chennai", "Tamil Nadu", 13.0827, 80.2707),
    (6, "Kolkata", "West Bengal", 22.5726, 88.3639),
    (7, "Hyderabad", "Telangana", 17.3850, 78.4867),
    (8, "Ahmedabad", "Gujarat", 23.0225, 72.5714),
]


def load_env():
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip())


def database_url():
    load_env()
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise SystemExit("DATABASE_URL is not set. Copy .env.example to .env and edit it.")
    return url


def dbt_env(url):
    """dbt reads connection parts from environment variables (see dbt/profiles.yml)."""
    p = urlparse(url)
    return {**os.environ, "PGHOST": p.hostname or "localhost", "PGPORT": str(p.port or 5432),
            "PGUSER": unquote(p.username or ""), "PGPASSWORD": unquote(p.password or ""),
            "PGDATABASE": p.path.lstrip("/"), "PYTHONUTF8": "1"}
