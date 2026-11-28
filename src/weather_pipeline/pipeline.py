"""Run the full pipeline: extract -> transform -> quality checks -> load.

Examples:
    python -m weather_pipeline.pipeline --start 2026-11-01 --end 2026-11-14
    python -m weather_pipeline.pipeline --sample        # no internet needed
    python -m weather_pipeline.pipeline --days-back 3 --history-dir history   # daily job
"""
import argparse
import logging
import uuid
from datetime import date, timedelta
from pathlib import Path

from . import config, extract, history, load, quality, transform

log = logging.getLogger("weather_pipeline")


def run(start: date, end: date, use_sample: bool = False,
        history_dir: Path | None = None) -> dict:
    run_date = date.today()
    run_id = f"{run_date.isoformat()}-{uuid.uuid4().hex[:8]}"
    log.info("Run %s: %s to %s (sample=%s)", run_id, start, end, use_sample)

    # 1. Extract + save raw JSON for every city
    frames = []
    for city in config.load_cities():
        if use_sample:
            payload = extract.load_sample_response(city)
        else:
            payload = extract.fetch_daily_weather(city, start, end)
        extract.save_raw(payload, city["city"], run_date)

        # 2. Transform each response into a flat table
        frames.append(transform.flatten_response(payload, city["city"]))

    df = transform.combine(frames)
    log.info("Transformed %d rows for %d cities", len(df), df["city"].nunique())

    # 3. Data quality gate
    results = quality.run_checks(df)
    for r in results:
        log.log(logging.ERROR if r.level == "error" else logging.WARNING,
                "DQ %s [%s]: %d rows - %s", r.name, r.level, r.failed_rows, r.message)
    if quality.has_errors(results):
        raise ValueError("Data quality checks failed, load stopped")

    # 4. Load: Parquet file, then warehouse merge.
    #    With a history folder, restore earlier days first and save them again after.
    if history_dir:
        history.restore(history_dir)
    parquet_path = load.write_parquet(df, run_date)
    counts = load.load_to_warehouse(parquet_path, run_id)
    if history_dir:
        history.export(history_dir)
    return counts


def main() -> None:
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s - %(message)s")

    yesterday = date.today() - timedelta(days=1)
    parser = argparse.ArgumentParser(description="Weather ELT pipeline")
    parser.add_argument("--start", type=date.fromisoformat, default=yesterday - timedelta(days=6))
    parser.add_argument("--end", type=date.fromisoformat, default=yesterday)
    parser.add_argument("--days-back", type=int,
                        help="load the last N days up to yesterday (overrides --start/--end)")
    parser.add_argument("--sample", action="store_true",
                        help="use saved sample responses instead of calling the API")
    parser.add_argument("--history-dir", type=Path,
                        help="folder with history CSVs to restore before and save after the load")
    args = parser.parse_args()

    if args.days_back:
        args.end = yesterday
        args.start = yesterday - timedelta(days=args.days_back - 1)

    if args.start > args.end:
        parser.error("--start must be on or before --end")

    counts = run(args.start, args.end, use_sample=args.sample, history_dir=args.history_dir)
    print(f"Done: {counts}")


if __name__ == "__main__":
    main()
