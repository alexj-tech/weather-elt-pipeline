import pandas as pd

from weather_pipeline import quality


def make_df(rows):
    return pd.DataFrame(rows, columns=[
        "city", "weather_date", "temp_max_c", "temp_min_c",
        "precipitation_mm", "wind_speed_max_kmh",
    ])


def test_clean_data_passes():
    df = make_df([["galway", "2026-11-01", 12.0, 6.0, 3.2, 30.0]])
    assert quality.run_checks(df) == []


def test_duplicate_key_is_error():
    row = ["galway", "2026-11-01", 12.0, 6.0, 3.2, 30.0]
    results = quality.run_checks(make_df([row, row]))
    assert quality.has_errors(results)
    assert results[0].name == "unique_city_date"


def test_min_above_max_is_error():
    df = make_df([["cork", "2026-11-01", 5.0, 9.0, 0.0, 20.0]])
    names = [r.name for r in quality.run_checks(df)]
    assert "min_le_max_temp" in names


def test_negative_rain_is_error():
    df = make_df([["cork", "2026-11-01", 10.0, 5.0, -1.0, 20.0]])
    assert quality.has_errors(quality.run_checks(df))


def test_missing_value_is_only_warning():
    df = make_df([["cork", "2026-11-01", None, 5.0, 1.0, 20.0]])
    results = quality.run_checks(df)
    assert len(results) == 1
    assert results[0].level == "warning"
    assert not quality.has_errors(results)
