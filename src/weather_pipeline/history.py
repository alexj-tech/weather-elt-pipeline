"""Keep the warehouse history between runs as CSV files in the repo.

The daily GitHub Actions job starts on a fresh machine every time, so the
DuckDB file is gone after each run. Before loading, we restore the history
tables from CSV. After loading, we export them again and the job commits
the CSV files. This way the data grows day by day and anyone can see it
on GitHub.
"""
import logging
from pathlib import Path

import duckdb

from . import config

log = logging.getLogger(__name__)

# table in the warehouse -> CSV file name
TABLES = {
    "core.daily_weather": "daily_weather.csv",
    "core.load_audit": "load_audit.csv",
}
# reporting view exported for easy reading on GitHub (not restored)
VIEWS = {
    "mart.monthly_city_summary": "monthly_city_summary.csv",
}


def _create_tables(con: duckdb.DuckDBPyConnection) -> None:
    sql = (config.PROJECT_ROOT / "sql" / "duckdb" / "01_create_tables.sql").read_text(encoding="utf-8")
    con.execute(sql)


def restore(history_dir: Path, warehouse_path: Path | None = None) -> int:
    """Load history CSVs into an empty warehouse. Returns rows restored."""
    warehouse_path = warehouse_path or config.WAREHOUSE_PATH
    warehouse_path.parent.mkdir(parents=True, exist_ok=True)
    restored = 0

    con = duckdb.connect(str(warehouse_path))
    try:
        _create_tables(con)
        for table, file_name in TABLES.items():
            path = history_dir / file_name
            if not path.exists():
                log.info("No history file %s yet, starting empty", path)
                continue
            # Replace whatever is in the table with the saved history
            con.execute(f"DELETE FROM {table}")
            con.execute(f"INSERT INTO {table} SELECT * FROM read_csv_auto(?, header=true)", [str(path)])
            n = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
            log.info("Restored %d rows into %s", n, table)
            restored += n
    finally:
        con.close()
    return restored


def export(history_dir: Path, warehouse_path: Path | None = None) -> None:
    """Write history tables and the monthly summary to CSV (sorted, so git diffs stay small)."""
    warehouse_path = warehouse_path or config.WAREHOUSE_PATH
    history_dir.mkdir(parents=True, exist_ok=True)

    order_by = {
        "core.daily_weather": "weather_date, city",
        "core.load_audit": "run_started_at",
        "mart.monthly_city_summary": "month, city",
    }
    con = duckdb.connect(str(warehouse_path))
    try:
        for name, file_name in {**TABLES, **VIEWS}.items():
            out = history_dir / file_name
            con.execute(
                f"COPY (SELECT * FROM {name} ORDER BY {order_by[name]}) TO '{out.as_posix()}' (HEADER, DELIMITER ',')"
            )
            log.info("Exported %s to %s", name, out)
    finally:
        con.close()
