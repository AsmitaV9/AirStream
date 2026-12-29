select d::date as date_day, extract(year from d)::int as year, extract(month from d)::int as month,
       extract(isodow from d)::int as iso_weekday, extract(isodow from d) in (6, 7) as is_weekend
from generate_series(
  (select min(date_day) from {{ ref('fact_air_quality_hourly') }}),
  (select max(date_day) from {{ ref('fact_air_quality_hourly') }}), interval '1 day') as d
