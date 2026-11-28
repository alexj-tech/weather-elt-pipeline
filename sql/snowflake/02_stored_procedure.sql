-- Stored procedure: COPY the newest Parquet files from S3 into staging,
-- MERGE them into the history table, and write an audit row.
-- Errors are caught and logged so the Task history shows what went wrong.

USE SCHEMA WEATHER_DB.CORE;

CREATE OR REPLACE PROCEDURE CORE.SP_LOAD_DAILY_WEATHER()
RETURNS VARCHAR
LANGUAGE SQL
EXECUTE AS CALLER
AS
$$
DECLARE
    started_at  TIMESTAMP_TZ DEFAULT CURRENT_TIMESTAMP();
    rows_staged NUMBER DEFAULT 0;
    rows_merged NUMBER DEFAULT 0;
BEGIN
    TRUNCATE TABLE STAGING.DAILY_WEATHER;

    -- 1. Load Parquet from S3. Snowflake remembers loaded files,
    --    so the same file is not loaded twice.
    COPY INTO STAGING.DAILY_WEATHER
    FROM (
        SELECT
            $1:city::VARCHAR,
            $1:weather_date::DATE,
            $1:temp_max_c::FLOAT,
            $1:temp_min_c::FLOAT,
            $1:precipitation_mm::FLOAT,
            $1:wind_speed_max_kmh::FLOAT,
            $1:loaded_at::TIMESTAMP_TZ,
            METADATA$FILENAME
        FROM @STAGING.WEATHER_S3_STAGE
    )
    PATTERN = '.*daily_weather[.]parquet';

    SELECT COUNT(*) INTO :rows_staged FROM STAGING.DAILY_WEATHER;

    -- 2. Upsert into history
    MERGE INTO CORE.DAILY_WEATHER t
    USING (
        -- keep only the latest row per key in case of overlapping files
        SELECT * FROM STAGING.DAILY_WEATHER
        QUALIFY ROW_NUMBER() OVER (PARTITION BY CITY, WEATHER_DATE ORDER BY LOADED_AT DESC) = 1
    ) s
    ON t.CITY = s.CITY AND t.WEATHER_DATE = s.WEATHER_DATE
    WHEN MATCHED THEN UPDATE SET
        TEMP_MAX_C = s.TEMP_MAX_C,
        TEMP_MIN_C = s.TEMP_MIN_C,
        PRECIPITATION_MM = s.PRECIPITATION_MM,
        WIND_SPEED_MAX_KMH = s.WIND_SPEED_MAX_KMH,
        UPDATED_AT = CURRENT_TIMESTAMP()
    WHEN NOT MATCHED THEN INSERT
        (CITY, WEATHER_DATE, TEMP_MAX_C, TEMP_MIN_C, PRECIPITATION_MM,
         WIND_SPEED_MAX_KMH, LOADED_AT, UPDATED_AT)
    VALUES
        (s.CITY, s.WEATHER_DATE, s.TEMP_MAX_C, s.TEMP_MIN_C, s.PRECIPITATION_MM,
         s.WIND_SPEED_MAX_KMH, s.LOADED_AT, CURRENT_TIMESTAMP());

    rows_merged := SQLROWCOUNT;

    INSERT INTO CORE.LOAD_AUDIT
    VALUES (:started_at, :rows_staged, :rows_merged, 'SUCCESS', NULL);

    RETURN 'Loaded ' || rows_staged || ' rows, merged ' || rows_merged;

EXCEPTION
    WHEN OTHER THEN
        INSERT INTO CORE.LOAD_AUDIT
        VALUES (:started_at, :rows_staged, 0, 'FAILED', :SQLERRM);
        RAISE;
END;
$$;
