SELECT source, extract(hour FROM observed_at AT TIME ZONE 'Asia/Kolkata')::int AS hour_ist,
       round(avg(value)::numeric, 1) AS avg_pm25
FROM analytics.fact_air_quality_hourly
WHERE pollutant_code = 'pm2_5' AND is_valid
GROUP BY 1, 2 ORDER BY 1, 2;
