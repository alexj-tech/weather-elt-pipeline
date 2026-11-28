-- Snowflake Task: run the stored procedure every day at 07:00 Irish time,
-- after the Python extract has written the new Parquet file to S3.

USE SCHEMA WEATHER_DB.CORE;

CREATE OR REPLACE TASK CORE.TASK_LOAD_DAILY_WEATHER
    WAREHOUSE = COMPUTE_WH
    SCHEDULE = 'USING CRON 0 7 * * * Europe/Dublin'
    COMMENT = 'Daily load of weather data from S3 into CORE.DAILY_WEATHER'
AS
    CALL CORE.SP_LOAD_DAILY_WEATHER();

-- Tasks are created suspended. Start it with:
ALTER TASK CORE.TASK_LOAD_DAILY_WEATHER RESUME;

-- Check recent runs:
-- SELECT * FROM TABLE(INFORMATION_SCHEMA.TASK_HISTORY(
--     TASK_NAME => 'TASK_LOAD_DAILY_WEATHER')) ORDER BY SCHEDULED_TIME DESC;
