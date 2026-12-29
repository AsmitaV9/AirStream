select 1 where (select count(*) from {{ ref('fact_air_quality_hourly') }})
            <> (select count(*) * 6 from {{ source('raw', 'air_quality_hourly') }})
