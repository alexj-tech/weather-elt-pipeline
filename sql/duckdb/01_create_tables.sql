-- Warehouse layout (same idea as a Snowflake database):
--   staging  : data from the latest run only, replaced every run
--   core     : full history, one row per city per day
--   mart     : views for reporting / BI tools

CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS core;
CREATE SCHEMA IF NOT EXISTS mart;

CREATE TABLE IF NOT EXISTS core.daily_weather (
    city                VARCHAR   NOT NULL,
    weather_date        DATE      NOT NULL,
    temp_max_c          DOUBLE,
    temp_min_c          DOUBLE,
    precipitation_mm    DOUBLE,
    wind_speed_max_kmh  DOUBLE,
    loaded_at           TIMESTAMPTZ NOT NULL,
    updated_at          TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (city, weather_date)
);

-- Simple audit table: one row per pipeline run
CREATE TABLE IF NOT EXISTS core.load_audit (
    run_id          VARCHAR     NOT NULL,
    run_started_at  TIMESTAMPTZ NOT NULL,
    rows_staged     INTEGER     NOT NULL,
    rows_inserted   INTEGER     NOT NULL,
    rows_updated    INTEGER     NOT NULL,
    status          VARCHAR     NOT NULL
);
