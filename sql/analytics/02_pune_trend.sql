SELECT d.source, d.date_day, round(d.avg_value::numeric, 1) AS pm25,
       round(avg(d.avg_value) OVER (PARTITION BY d.source ORDER BY d.date_day
             RANGE BETWEEN INTERVAL '6 days' PRECEDING AND CURRENT ROW)::numeric, 1) AS rolling_7d
FROM analytics.agg_city_daily d JOIN analytics.dim_city c USING (city_id)
WHERE c.city_name = 'Pune' AND d.pollutant_code = 'pm2_5' AND d.is_complete
ORDER BY d.source, d.date_day;
