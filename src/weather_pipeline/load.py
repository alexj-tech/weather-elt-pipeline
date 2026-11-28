"""Load step: write Parquet, then load it into the DuckDB warehouse.

Flow (mirrors an S3 -> Snowflake setup):
  1. DataFrame  -> Parquet file in data/staging/   (like staging in S3)
  2. Parquet    -> staging.daily_weather table      (like COPY INTO)
  3. staging    -> core.daily_weather via MERGE     (like a stored procedure)
"""
import logging
from datetime import date, datetime, timezone
from pathlib import Path

import duckdb
import pandas as pd

from . import config

log = logging.getLogger(__name__)
SQL_DIR = config.PROJECT_ROOT / "sql" / "duckdb"


def write_parquet(df: pd.DataFrame, run_date: date, staging_dir: Path | None = None) -> Path:
    """Save the cleaned data as a Parquet file, one folder per run date."""
    staging_dir = staging_dir or config.STAGING_DIR
    folder = staging_dir / f"run_date={run_date.isoformat()}"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "daily_weather.parquet"
    df.to_parquet(path, index=False)
    return path


def _run_sql_file(con: duckdb.DuckDBPyConnection, name: str) -> None:
    con.execute((SQL_DIR / name).read_text(encoding="utf-8"))


def load_to_warehouse(parquet_path: Path, run_id: str,
                      warehouse_path: Path | None = None) -> dict:
    """Load one Parquet file into the warehouse and return row counts."""
    warehouse_path = warehouse_path or config.WAREHOUSE_PATH
    warehouse_path.parent.mkdir(parents=True, exist_ok=True)
    started = datetime.now(timezone.utc)

    con = duckdb.connect(str(warehouse_path))
    try:
        _run_sql_file(con, "01_create_tables.sql")

        # Replace staging with this run's data only
        con.execute(
            "CREATE OR REPLACE TABLE staging.daily_weather AS "
            "SELECT city, CAST(weather_date AS DATE) AS weather_date, temp_max_c, temp_min_c, "
            "precipitation_mm, wind_speed_max_kmh, loaded_at "
            "FROM read_parquet(?)",
            [str(parquet_path)],
        )
        staged = con.execute("SELECT count(*) FROM staging.daily_weather").fetchone()[0]

        # Count new vs existing keys before the merge, for the audit log
        inserted = con.execute("""
            SELECT count(*) FROM staging.daily_weather s
            WHERE NOT EXISTS (
                SELECT 1 FROM core.daily_weather c
                WHERE c.city = s.city AND c.weather_date = s.weather_date)
        """).fetchone()[0]
        updated = staged - inserted

        # Do the merge and the audit insert as one transaction
        con.execute("BEGIN TRANSACTION")
        _run_sql_file(con, "02_merge_daily_weather.sql")
        con.execute(
            "INSERT INTO core.load_audit VALUES (?, ?, ?, ?, ?, 'success')",
            [run_id, started, staged, inserted, updated],
        )
        con.execute("COMMIT")

        _run_sql_file(con, "03_mart_views.sql")
    except Exception:
        # Undo a half-finished merge; ignore the error if no transaction was open
        try:
            con.execute("ROLLBACK")
        except duckdb.Error:
            pass
        raise
    finally:
        con.close()

    counts = {"staged": staged, "inserted": inserted, "updated": updated}
    log.info("Warehouse load done: %s", counts)
    return counts
