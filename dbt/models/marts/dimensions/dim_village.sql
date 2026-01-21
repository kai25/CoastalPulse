{{
  config(
    description="Village master dimension with geographic coordinates and metadata",
    materialized='table',
    schema='marts'
  )
}}

select
  village_id,
  village_name,
  latitude,
  longitude,
  -- PostGIS point for spatial queries
  st_point(longitude, latitude)::geography as geom,
  true as is_active,
  current_timestamp as dbt_loaded_at
from {{ ref('seed_village_master') }}
where is_active = true
order by village_name
