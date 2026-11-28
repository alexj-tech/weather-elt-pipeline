"""End-to-end test of the load step using a temporary warehouse."""
import json
from datetime import date
from pathlib import Path

import duckdb

from weather_pipeline import load, transform

FIXTURES = Path(__file__).parent / "fixtures"


def build_df(cities):
    frames = []
    for c in cities:
        payload = json.loads((FIXTURES / f"{c}.json").read_text(encoding="utf-8"))
        frames.append(transform.flatten_response(payload, c))
    return transform.combine(frames)


def test_load_is_idempotent(tmp_path):
    df = build_df(["galway", "dublin"])
    warehouse = tmp_path / "test.duckdb"
    parquet = load.write_parquet(df, date(2026, 11, 15), staging_dir=tmp_path / "staging")

    first = load.load_to_warehouse(parquet, "run-1", warehouse_path=warehouse)
    second = load.load_to_warehouse(parquet, "run-2", warehouse_path=warehouse)

    # First run inserts everything, second run only updates
    assert first == {"staged": len(df), "inserted": len(df), "updated": 0}
    assert second == {"staged": len(df), "inserted": 0, "updated": len(df)}

    con = duckdb.connect(str(warehouse))
    total = con.execute("SELECT count(*) FROM core.daily_weather").fetchone()[0]
    audits = con.execute("SELECT count(*) FROM core.load_audit").fetchone()[0]
    con.close()
    assert total == len(df)
    assert audits == 2


def test_mart_view_has_one_row_per_city_month(tmp_path):
    df = build_df(["galway", "dublin", "cork"])
    warehouse = tmp_path / "test.duckdb"
    parquet = load.write_parquet(df, date(2026, 11, 15), staging_dir=tmp_path / "staging")
    load.load_to_warehouse(parquet, "run-1", warehouse_path=warehouse)

    con = duckdb.connect(str(warehouse))
    rows = con.execute("SELECT city, days_recorded FROM mart.monthly_city_summary").fetchall()
    con.close()
    assert sorted(r[0] for r in rows) == ["cork", "dublin", "galway"]
    assert all(r[1] == 14 for r in rows)
