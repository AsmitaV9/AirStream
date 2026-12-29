select city_id, city_name, state, latitude, longitude from {{ source('raw', 'cities') }}
