-- Unpivot to one row per source, city, hour and pollutant, and flag validity.
with long as (
  select r.source, r.city_id, r.observed_at, r.updated_at, v.pollutant_code, v.value
  from {{ source('raw', 'air_quality_hourly') }} r
  cross join lateral (values
    ('pm10', r.pm10), ('pm2_5', r.pm2_5), ('carbon_monoxide', r.carbon_monoxide),
    ('nitrogen_dioxide', r.nitrogen_dioxide), ('sulphur_dioxide', r.sulphur_dioxide), ('ozone', r.ozone)
  ) as v(pollutant_code, value)
)
select l.*, (l.value is not null and l.value >= 0 and l.value <= p.max_valid) as is_valid
from long l join {{ ref('dim_pollutant') }} p using (pollutant_code)
