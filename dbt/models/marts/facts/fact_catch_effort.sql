{{
  config(
    description="Joined fact table combining daily catch and effort data",
    materialized='table',
    schema='marts',
    tags=["daily"]
  )
}}

with stg_catch as (
  select * from {{ ref('stg_catch') }}
),

stg_effort as (
  select * from {{ ref('stg_effort') }}
),

-- Join catch and effort on date + village
joined as (
  select
    coalesce(c.submission_date, e.submission_date) as submission_date,
    coalesce(c.village_name, e.village_name) as village_name,
    c.id as catch_id,
    e.id as effort_id,
    c.fisher_name,
    c.species_standardized as species_name,
    c.gear_type,
    c.catch_kg,
    c.catch_count,
    e.num_boats,
    e.num_fishers,
    e.effort_hours,
    e.standardized_effort,
    e.fishing_method,
    current_timestamp as dbt_loaded_at
  from stg_catch c
  full outer join stg_effort e
    on c.submission_date = e.submission_date
    and lower(trim(c.village_name)) = lower(trim(e.village_name))
)

select * from joined
