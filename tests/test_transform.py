import json
from pathlib import Path

import pandas as pd
import pytest

from weather_pipeline import transform

FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture(name):
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def test_flatten_gives_one_row_per_day():
    payload = load_fixture("galway")
    df = transform.flatten_response(payload, "galway")

    assert len(df) == len(payload["daily"]["time"])
    assert list(df.columns) == list(transform.SCHEMA)
    assert (df["city"] == "galway").all()


def test_flatten_sets_correct_types():
    df = transform.flatten_response(load_fixture("dublin"), "dublin")
    assert pd.api.types.is_datetime64_any_dtype(df["weather_date"])
    assert df["temp_max_c"].dtype == "float64"


def test_missing_values_stay_missing():
    # cork.json has one null temperature on purpose
    df = transform.flatten_response(load_fixture("cork"), "cork")
    assert df["temp_max_c"].isna().sum() == 1


def test_flatten_rejects_empty_response():
    with pytest.raises(ValueError):
        transform.flatten_response({"latitude": 1.0}, "nowhere")


def test_combine_removes_duplicates():
    df = transform.flatten_response(load_fixture("galway"), "galway")
    combined = transform.combine([df, df])
    assert len(combined) == len(df)


def test_combine_empty_list_returns_empty_table():
    assert transform.combine([]).empty
