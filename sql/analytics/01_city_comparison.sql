SELECT f.source, c.city_name, round(avg(f.value)::numeric, 1) AS avg_pm25, count(*) AS valid_hours,
       rank() OVER (PARTITION BY f.source ORDER BY avg(f.value) DESC) AS pollution_rank
FROM analytics.fact_air_quality_hourly f JOIN analytics.dim_city c USING (city_id)
WHERE f.pollutant_code = 'pm2_5' AND f.is_valid
GROUP BY f.source, c.city_name ORDER BY f.source, pollution_rank;
