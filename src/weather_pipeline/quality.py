"""Simple data quality checks that run before loading.

Each check returns a list of problems. "Error" problems stop the load,
"warning" problems are only logged. This keeps bad data out of the
warehouse without failing the whole run for small gaps.
"""
from dataclasses import dataclass

import pandas as pd


@dataclass
class CheckResult:
    name: str
    level: str      # "error" or "warning"
    failed_rows: int
    message: str


def run_checks(df: pd.DataFrame) -> list[CheckResult]:
    results: list[CheckResult] = []

    # 1. Primary key must be unique (one row per city per day)
    dupes = int(df.duplicated(subset=["city", "weather_date"]).sum())
    if dupes:
        results.append(CheckResult("unique_city_date", "error", dupes,
                                   "duplicate city/date rows"))

    # 2. Key columns must not be empty
    null_keys = int(df[["city", "weather_date"]].isna().any(axis=1).sum())
    if null_keys:
        results.append(CheckResult("not_null_keys", "error", null_keys,
                                   "city or date is missing"))

    # 3. Min temperature should not be above max temperature
    both = df.dropna(subset=["temp_min_c", "temp_max_c"])
    bad_range = int((both["temp_min_c"] > both["temp_max_c"]).sum())
    if bad_range:
        results.append(CheckResult("min_le_max_temp", "error", bad_range,
                                   "temp_min_c is greater than temp_max_c"))

    # 4. Values must be physically possible
    neg_rain = int((df["precipitation_mm"] < 0).sum())
    if neg_rain:
        results.append(CheckResult("non_negative_rain", "error", neg_rain,
                                   "negative precipitation"))

    # 5. Missing measurements are allowed but reported
    missing = int(df[["temp_max_c", "temp_min_c", "precipitation_mm"]].isna().any(axis=1).sum())
    if missing:
        results.append(CheckResult("missing_measurements", "warning", missing,
                                   "rows with at least one missing measurement"))

    return results


def has_errors(results: list[CheckResult]) -> bool:
    return any(r.level == "error" for r in results)
