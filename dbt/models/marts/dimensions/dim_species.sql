{{
  config(
    description="Species master dimension with standardized names and categories",
    materialized='table',
    schema='marts'
  )
}}

select
  row_number() over (order by standardized_name) as species_id,
  standardized_name as species_name,
  scientific_name,
  category,
  case
    when category in ('pelagic', 'demersal') then 'finfish'
    when category in ('cephalopod') then 'invertebrate'
    when category in ('crustacean') then 'invertebrate'
    else 'other'
  end as species_group,
  true as is_active,
  current_timestamp as dbt_loaded_at
from {{ ref('seed_species_lookup') }}
where is_active = true
group by standardized_name, scientific_name, category
order by standardized_name
