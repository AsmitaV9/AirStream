SELECT d.source, c.city_name, p.pollutant_code, count(*) AS complete_days,
       count(*) FILTER (WHERE d.avg_value > p.who_24h_guideline) AS days_above_who
FROM analytics.agg_city_daily d
JOIN analytics.dim_city c USING (city_id) JOIN analytics.dim_pollutant p USING (pollutant_code)
WHERE d.is_complete AND p.who_24h_guideline IS NOT NULL
GROUP BY 1, 2, 3 ORDER BY 1, 3, days_above_who DESC, 2;
