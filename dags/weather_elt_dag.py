"""Airflow DAG that runs the weather pipeline once a day.

Each step is its own task, so a failed load can be retried without
calling the API again. Data passes between tasks as files, not XCom,
because files scale to large volumes.
"""
from datetime import date, datetime, timedelta

from airflow.decorators import dag, task

DEFAULT_ARGS = {
    "owner": "data-engineering",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}


@dag(
    dag_id="weather_elt_daily",
    schedule="0 6 * * *",           # every day at 06:00
    start_date=datetime(2026, 11, 1),
    catchup=False,
    default_args=DEFAULT_ARGS,
    tags=["elt", "weather"],
)
def weather_elt_daily():

    @task
    def extract(ds=None) -> list[str]:
        """Call the API for yesterday and save raw JSON files."""
        from weather_pipeline import config, extract as ex

        day = date.fromisoformat(ds) - timedelta(days=1)
        paths = []
        for city in config.load_cities():
            payload = ex.fetch_daily_weather(city, day, day)
            paths.append(str(ex.save_raw(payload, city["city"], date.fromisoformat(ds))))
        return paths

    @task
    def transform_and_check(raw_paths: list[str], ds=None) -> str:
        """Flatten the JSON, run quality checks, write Parquet."""
        import json
        from pathlib import Path

        from weather_pipeline import load, quality, transform

        frames = []
        for p in raw_paths:
            payload = json.loads(Path(p).read_text(encoding="utf-8"))
            frames.append(transform.flatten_response(payload, Path(p).stem))
        df = transform.combine(frames)

        if quality.has_errors(quality.run_checks(df)):
            raise ValueError("Data quality checks failed")
        return str(load.write_parquet(df, date.fromisoformat(ds)))

    @task
    def load_warehouse(parquet_path: str, run_id=None) -> dict:
        """Merge the Parquet file into the warehouse."""
        from pathlib import Path

        from weather_pipeline import load

        return load.load_to_warehouse(Path(parquet_path), run_id)

    load_warehouse(transform_and_check(extract()))


weather_elt_daily()
