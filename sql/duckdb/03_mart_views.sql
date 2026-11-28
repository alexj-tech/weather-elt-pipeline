-- Reporting views built on top of the history table

CREATE OR REPLACE VIEW mart.monthly_city_summary AS
SELECT
    city,
    date_trunc('month', weather_date)::DATE  AS month,
    count(*)                                 AS days_recorded,
    round(avg(temp_max_c), 1)                AS avg_temp_max_c,
    round(avg(temp_min_c), 1)                AS avg_temp_min_c,
    round(sum(precipitation_mm), 1)          AS total_rain_mm,
    count(*) FILTER (WHERE precipitation_mm >= 1.0) AS rainy_days,
    max(wind_speed_max_kmh)                  AS max_wind_kmh
FROM core.daily_weather
GROUP BY city, date_trunc('month', weather_date);

-- Wettest day per city, using a window function
CREATE OR REPLACE VIEW mart.wettest_day_per_city AS
SELECT city, weather_date, precipitation_mm
FROM (
    SELECT
        city,
        weather_date,
        precipitation_mm,
        row_number() OVER (PARTITION BY city ORDER BY precipitation_mm DESC) AS rn
    FROM core.daily_weather
    WHERE precipitation_mm IS NOT NULL
)
WHERE rn = 1;
