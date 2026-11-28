-- Snowflake version of the warehouse load.
-- In production the Parquet files are uploaded to S3, and Snowflake reads
-- them through an external stage. Replace the placeholders <...> first.

USE ROLE SYSADMIN;
CREATE DATABASE IF NOT EXISTS WEATHER_DB;
CREATE SCHEMA IF NOT EXISTS WEATHER_DB.STAGING;
CREATE SCHEMA IF NOT EXISTS WEATHER_DB.CORE;
USE SCHEMA WEATHER_DB.STAGING;

-- Parquet file format
CREATE OR REPLACE FILE FORMAT PARQUET_FMT
    TYPE = PARQUET;

-- External stage that points at the S3 folder the pipeline writes to.
-- The storage integration is created once by an ACCOUNTADMIN.
CREATE OR REPLACE STAGE WEATHER_S3_STAGE
    URL = 's3://<your-bucket>/weather/staging/'
    STORAGE_INTEGRATION = <your_s3_integration>
    FILE_FORMAT = PARQUET_FMT;

-- Staging table: refilled on every run
CREATE OR REPLACE TABLE STAGING.DAILY_WEATHER (
    CITY                VARCHAR,
    WEATHER_DATE        DATE,
    TEMP_MAX_C          FLOAT,
    TEMP_MIN_C          FLOAT,
    PRECIPITATION_MM    FLOAT,
    WIND_SPEED_MAX_KMH  FLOAT,
    LOADED_AT           TIMESTAMP_TZ,
    SOURCE_FILE         VARCHAR
);

-- History table
CREATE TABLE IF NOT EXISTS CORE.DAILY_WEATHER (
    CITY                VARCHAR NOT NULL,
    WEATHER_DATE        DATE    NOT NULL,
    TEMP_MAX_C          FLOAT,
    TEMP_MIN_C          FLOAT,
    PRECIPITATION_MM    FLOAT,
    WIND_SPEED_MAX_KMH  FLOAT,
    LOADED_AT           TIMESTAMP_TZ,
    UPDATED_AT          TIMESTAMP_TZ,
    CONSTRAINT PK_DAILY_WEATHER PRIMARY KEY (CITY, WEATHER_DATE)
);

CREATE TABLE IF NOT EXISTS CORE.LOAD_AUDIT (
    RUN_STARTED_AT  TIMESTAMP_TZ,
    ROWS_STAGED     NUMBER,
    ROWS_MERGED     NUMBER,
    STATUS          VARCHAR,
    ERROR_MESSAGE   VARCHAR
);
