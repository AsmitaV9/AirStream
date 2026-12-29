-- Feature table for future next-day PM2.5 forecasting. Calendar joins avoid using the wrong day across gaps.
with d as (
  select source, city_id, date_day, avg_value as pm25
  from {{ ref('agg_city_daily') }} where pollutant_code = 'pm2_5' and is_complete
)
select d.source, d.city_id, d.date_day, d.pm25,
       y.pm25 as pm25_lag_1d, w.pm25 as pm25_lag_7d, n.pm25 as target_pm25_next_day
from d
left join d y on y.source = d.source and y.city_id = d.city_id and y.date_day = d.date_day - 1
left join d w on w.source = d.source and w.city_id = d.city_id and w.date_day = d.date_day - 7
left join d n on n.source = d.source and n.city_id = d.city_id and n.date_day = d.date_day + 1
