{{ config(materialized='incremental', incremental_strategy='delete+insert',
          unique_key=['source', 'city_id', 'observed_at', 'pollutant_code'],
          indexes=[{'columns': ['source', 'city_id', 'observed_at', 'pollutant_code'], 'unique': True},
                   {'columns': ['updated_at']}]) }}
select source, city_id, pollutant_code, observed_at,
       (observed_at at time zone 'Asia/Kolkata')::date as date_day,
       value, is_valid, updated_at
from {{ ref('stg_readings') }}
{% if is_incremental() %}
where updated_at >= (select coalesce(max(updated_at), '-infinity') from {{ this }})
{% endif %}
