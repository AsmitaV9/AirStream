-- Dates are India local days. is_complete needs at least 18 valid hours.
select source, city_id, pollutant_code, date_day,
       count(*) filter (where is_valid) as valid_hours,
       avg(value) filter (where is_valid) as avg_value,
       max(value) filter (where is_valid) as max_value,
       count(*) filter (where is_valid) >= 18 as is_complete
from {{ ref('fact_air_quality_hourly') }}
group by 1, 2, 3, 4
