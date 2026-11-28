"""Transform step: turn the nested API JSON into a flat, typed table."""
from datetime import datetime, timezone

import pandas as pd

# Final column names and types for the staging table
SCHEMA = {
    "city": "string",
    "weather_date": "datetime64[ns]",
    "temp_max_c": "float64",
    "temp_min_c": "float64",
    "precipitation_mm": "float64",
    "wind_speed_max_kmh": "float64",
    "loaded_at": "datetime64[ns, UTC]",
}

# Mapping from API field names to our column names
RENAME = {
    "time": "weather_date",
    "temperature_2m_max": "temp_max_c",
    "temperature_2m_min": "temp_min_c",
    "precipitation_sum": "precipitation_mm",
    "wind_speed_10m_max": "wind_speed_max_kmh",
}


def flatten_response(payload: dict, city_name: str) -> pd.DataFrame:
    """Convert one API response into one row per city per day.

    The API returns columns as parallel lists inside "daily", e.g.
    {"time": [...], "temperature_2m_max": [...]}. A DataFrame can read
    that shape directly.
    """
    daily = payload.get("daily")
    if not daily or "time" not in daily:
        raise ValueError(f"Response for {city_name} has no 'daily' data")

    df = pd.DataFrame(daily).rename(columns=RENAME)
    df["city"] = city_name
    df["weather_date"] = pd.to_datetime(df["weather_date"])
    df["loaded_at"] = datetime.now(timezone.utc)

    # Keep only known columns, in a fixed order, with fixed types
    df = df[list(SCHEMA)].astype(SCHEMA)
    return df


def combine(frames: list[pd.DataFrame]) -> pd.DataFrame:
    """Join all city tables and drop exact duplicate city/date rows."""
    if not frames:
        return pd.DataFrame({col: pd.Series(dtype=t) for col, t in SCHEMA.items()})
    df = pd.concat(frames, ignore_index=True)
    return df.drop_duplicates(subset=["city", "weather_date"], keep="last")
