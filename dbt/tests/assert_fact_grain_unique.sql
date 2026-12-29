select source, city_id, observed_at, pollutant_code from {{ ref('fact_air_quality_hourly') }}
group by 1, 2, 3, 4 having count(*) > 1
