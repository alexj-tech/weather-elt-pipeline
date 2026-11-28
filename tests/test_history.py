"""History CSVs must survive a fresh machine: export, restore, load again."""
import json
from datetime import date
from pathlib import Path

import duckdb

from weather_pipeline import history, load, transform

FIXTURES = Path(__file__).parent / "fixtures"


def df_for(city):
    payload = json.loads((FIXTURES / f"{city}.json").read_text(encoding="utf-8"))
    return transform.flatten_response(payload, city)


def count(warehouse, table):
    con = duckdb.connect(str(warehouse))
    n = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
    con.close()
    return n


def test_history_round_trip(tmp_path):
    hist = tmp_path / "history"

    # Day 1: first machine loads Galway and exports history
    wh1 = tmp_path / "run1.duckdb"
    p1 = load.write_parquet(df_for("galway"), date(2026, 11, 15), staging_dir=tmp_path / "s1")
    load.load_to_warehouse(p1, "run-1", warehouse_path=wh1)
    history.export(hist, warehouse_path=wh1)
    assert (hist / "daily_weather.csv").exists()
    assert (hist / "monthly_city_summary.csv").exists()

    # Day 2: a brand new machine restores history, then loads Dublin
    wh2 = tmp_path / "run2.duckdb"
    restored = history.restore(hist, warehouse_path=wh2)
    assert restored == 14 + 1          # 14 weather rows + 1 audit row
    p2 = load.write_parquet(df_for("dublin"), date(2026, 11, 16), staging_dir=tmp_path / "s2")
    counts = load.load_to_warehouse(p2, "run-2", warehouse_path=wh2)

    assert counts["inserted"] == 14
    assert count(wh2, "core.daily_weather") == 28   # both cities kept
    assert count(wh2, "core.load_audit") == 2


def test_restore_with_no_history_starts_empty(tmp_path):
    wh = tmp_path / "empty.duckdb"
    assert history.restore(tmp_path / "missing", warehouse_path=wh) == 0
    assert count(wh, "core.daily_weather") == 0
