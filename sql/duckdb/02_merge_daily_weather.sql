-- Upsert the latest staging data into the history table.
-- Re-running the same dates is safe: rows are updated, not duplicated.
MERGE INTO core.daily_weather AS target
USING staging.daily_weather AS source
    ON  target.city = source.city
    AND target.weather_date = source.weather_date
WHEN MATCHED THEN UPDATE SET
    temp_max_c         = source.temp_max_c,
    temp_min_c         = source.temp_min_c,
    precipitation_mm   = source.precipitation_mm,
    wind_speed_max_kmh = source.wind_speed_max_kmh,
    updated_at         = now()
WHEN NOT MATCHED THEN INSERT (
    city, weather_date, temp_max_c, temp_min_c,
    precipitation_mm, wind_speed_max_kmh, loaded_at, updated_at
) VALUES (
    source.city, source.weather_date, source.temp_max_c, source.temp_min_c,
    source.precipitation_mm, source.wind_speed_max_kmh, source.loaded_at, now()
);
