"""Extract step: call the weather API and save the raw JSON.

Keeping the raw response on disk means we can re-run the transform
later without calling the API again (useful for debugging and backfills).
"""
import json
import logging
import time
from datetime import date
from pathlib import Path

import requests

from . import config

log = logging.getLogger(__name__)


def fetch_daily_weather(city: dict, start: date, end: date,
                        retries: int = 3, backoff_seconds: float = 2.0) -> dict:
    """Call Open-Meteo for one city and date range.

    Retries on network errors and 5xx / 429 responses with a growing wait,
    the same pattern used for SAP REST/OData APIs in production.
    """
    params = {
        "latitude": city["latitude"],
        "longitude": city["longitude"],
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "daily": ",".join(config.DAILY_FIELDS),
        "timezone": config.TIMEZONE,
    }

    for attempt in range(1, retries + 1):
        try:
            response = requests.get(config.API_URL, params=params, timeout=30)
            # Retry only on errors that are usually temporary
            if response.status_code == 429 or response.status_code >= 500:
                raise requests.HTTPError(f"temporary error {response.status_code}")
            response.raise_for_status()
            return response.json()
        except (requests.ConnectionError, requests.Timeout, requests.HTTPError) as err:
            if attempt == retries:
                raise
            wait = backoff_seconds * attempt
            log.warning("API call for %s failed (%s). Retry %d in %.0fs",
                        city["city"], err, attempt, wait)
            time.sleep(wait)

    raise RuntimeError("unreachable")  # keeps type checkers happy


def load_sample_response(city: dict) -> dict:
    """Return a saved API response, so the pipeline can run without internet."""
    path = config.SAMPLE_DIR / f"{city['city']}.json"
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_raw(payload: dict, city_name: str, run_date: date, raw_dir: Path | None = None) -> Path:
    """Write the raw API response to data/raw/<run_date>/<city>.json."""
    raw_dir = raw_dir or config.RAW_DIR
    folder = raw_dir / run_date.isoformat()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{city_name}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
    return path
