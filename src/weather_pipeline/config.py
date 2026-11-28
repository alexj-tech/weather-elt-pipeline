"""Central settings for the pipeline.

Values can be overridden with environment variables, so the same code
runs on a laptop, in Docker and inside Airflow without changes.
"""
import json
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Open-Meteo historical weather API (free, no API key needed)
API_URL = os.getenv("WEATHER_API_URL", "https://archive-api.open-meteo.com/v1/archive")
DAILY_FIELDS = [
    "temperature_2m_max",
    "temperature_2m_min",
    "precipitation_sum",
    "wind_speed_10m_max",
]
TIMEZONE = "Europe/Dublin"

# Where files and the local warehouse live
DATA_DIR = Path(os.getenv("WEATHER_DATA_DIR", PROJECT_ROOT / "data"))
RAW_DIR = DATA_DIR / "raw"          # untouched API responses (JSON)
STAGING_DIR = DATA_DIR / "staging"  # cleaned data as Parquet
WAREHOUSE_PATH = Path(os.getenv("WEATHER_WAREHOUSE", DATA_DIR / "warehouse.duckdb"))

# Sample responses used for offline runs and tests
SAMPLE_DIR = PROJECT_ROOT / "tests" / "fixtures"


def load_cities() -> list[dict]:
    """Read the list of cities to collect weather for."""
    with open(PROJECT_ROOT / "config" / "cities.json", encoding="utf-8") as f:
        return json.load(f)
