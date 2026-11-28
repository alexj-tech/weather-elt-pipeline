# Weather ELT Pipeline: REST API → Parquet → Warehouse

![CI](https://github.com/alexj-tech/weather-elt-pipeline/actions/workflows/ci.yml/badge.svg)
![Daily load](https://github.com/alexj-tech/weather-elt-pipeline/actions/workflows/daily-load.yml/badge.svg)

A daily batch pipeline that pulls weather data for four Irish cities from the
[Open-Meteo](https://open-meteo.com/) REST API, cleans and checks it, stages it
as Parquet and loads it into a warehouse with an idempotent `MERGE`.

It follows the same pattern I used at Signify for SAP-to-Snowflake integrations
(API → S3/Parquet → Snowflake stored procedure → scheduled Task), rebuilt here
with open-source tools so anyone can run it locally.

## Architecture

```mermaid
flowchart LR
    A[Open-Meteo REST API] -->|requests + retries| B[Raw JSON<br/>data/raw/]
    B -->|pandas: flatten + types| C{Data quality<br/>checks}
    C -->|pass| D[Parquet<br/>data/staging/]
    C -->|fail| X[Stop load + log]
    D -->|read_parquet| E[(staging.daily_weather)]
    E -->|MERGE| F[(core.daily_weather)]
    F --> G[mart views<br/>monthly summary, wettest day]
    H[Airflow DAG / Snowflake Task] -.schedules.-> A
```

| Layer   | Local version (runs anywhere) | Production version (in `sql/snowflake/`) |
|---------|-------------------------------|------------------------------------------|
| Staging | Parquet files on disk         | Parquet files in Amazon S3               |
| Load    | DuckDB `read_parquet`         | `COPY INTO` from an external stage       |
| Upsert  | DuckDB `MERGE`                | Stored procedure with `MERGE` + error handling |
| Schedule| Airflow DAG                   | Snowflake Task with CRON schedule        |

## Features

- **Extract** with retries and back-off for temporary API errors (429 / 5xx)
- **Raw zone**: every API response saved as JSON, so a run can be replayed without calling the API again
- **Transform** nested JSON into a typed, flat table (one row per city per day)
- **Data quality gate**: unique keys, not-null keys, min ≤ max temperature, no negative rain; missing values logged as warnings
- **Idempotent load**: re-running the same dates updates rows instead of creating duplicates
- **Audit table** with rows staged / inserted / updated per run
- **Reporting views** using aggregates, `FILTER` and window functions
- **Snowflake scripts**: external S3 stage, `COPY INTO`, SQL stored procedure with exception handling, daily Task
- **Airflow DAG** with separate extract / transform / load tasks and retries
- **Tests + CI**: 15 pytest tests and an end-to-end run on every push (GitHub Actions)
- **Docker** image for a one-command run
- **Runs every day for real**: a scheduled GitHub Actions job loads live data each morning and commits the growing history to [`history/`](history/)

## Daily production run

The [`daily-load`](.github/workflows/daily-load.yml) workflow runs at 06:17 UTC every day:

1. Restores the warehouse history from the CSV files in [`history/`](history/) (each run starts on a fresh machine)
2. Calls the live Open-Meteo API for the last 3 days, so a missed day is filled in on the next run
3. Runs the quality checks and merges the data (overlapping days are updated, never duplicated)
4. Exports the history again and commits it back to this repo

What you can see in the repo:

| File | What it shows |
|------|---------------|
| [`history/daily_weather.csv`](history/daily_weather.csv) | Every day loaded so far, one row per city per day |
| [`history/load_audit.csv`](history/load_audit.csv) | One row per run: rows staged, inserted, updated |
| [`history/monthly_city_summary.csv`](history/monthly_city_summary.csv) | Monthly averages, rain totals and rainy days per city |

The commit history and the Actions tab show every run, including any that failed and why.

## Project structure

```
├── config/cities.json            # cities to collect
├── src/weather_pipeline/
│   ├── extract.py                # API calls + raw JSON
│   ├── transform.py              # JSON -> typed DataFrame
│   ├── quality.py                # data quality checks
│   ├── load.py                   # Parquet + DuckDB MERGE + audit
│   ├── history.py                # restore/export history between daily runs
│   └── pipeline.py               # CLI that runs all steps
├── sql/duckdb/                   # local warehouse DDL, MERGE, mart views
├── sql/snowflake/                # stage, stored procedure, Task
├── dags/weather_elt_dag.py       # Airflow DAG
├── tests/                        # pytest tests + sample API responses
├── history/                      # data committed by the daily run
├── Dockerfile
└── .github/workflows/            # ci.yml (tests) + daily-load.yml (schedule)
```

## How to run

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Run with saved sample data (no internet needed)
PYTHONPATH=src python -m weather_pipeline.pipeline --sample

# Run against the real API for a date range
PYTHONPATH=src python -m weather_pipeline.pipeline --start 2026-11-01 --end 2026-11-14

# Run tests
pytest -v
```

With Docker:

```bash
docker build -t weather-elt .
docker run --rm weather-elt
```

Query the results:

```python
import duckdb
con = duckdb.connect("data/warehouse.duckdb")
con.sql("SELECT * FROM mart.monthly_city_summary").show()
con.sql("SELECT * FROM core.load_audit").show()
```

## Using the Airflow DAG

Copy `dags/weather_elt_dag.py` into your Airflow `dags/` folder and add this
project's `src/` folder to `PYTHONPATH` on the Airflow workers. The DAG runs at
06:00 every day and loads the previous day's data.

## Design decisions

- **Files between steps, not memory.** Each step writes a file the next step reads. A failed load can be retried without another API call, and the same design works when the data grows.
- **Staging table is replaced, history table is merged.** Staging only holds the current run, which keeps the `MERGE` small and fast.
- **Quality checks before load.** Bad data stops at the gate instead of reaching reports. Gaps in the source (missing values) are warnings, not failures, so one missing reading does not block a whole day.

## Tech stack

Python · pandas · PyArrow / Parquet · DuckDB · SQL · Snowflake (stages, COPY INTO, stored procedures, Tasks) · Apache Airflow · pytest · Docker · GitHub Actions
