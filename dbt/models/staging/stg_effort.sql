{{
  config(
    description="Standardized effort data. Converts effort units to comparable standard.",
    tags=["daily"]
  )
}}

with raw_effort as (
  select
    id,
    submission_date,
    village_name,
    num_boats,
    num_fishers,
    effort_hours,
    fishing_method,
    _airbyte_extracted_at as extracted_at,
    _airbyte_loaded_at as loaded_at
  from {{ source('raw', 'raw_effort') }}
  where submission_date is not null
),

-- Standardize effort to common unit (fisher-hours)
standardize_effort as (
  select
    id,
    submission_date,
    village_name,
    num_boats,
    num_fishers,
    effort_hours,
    fishing_method,
    extracted_at,
    loaded_at,
    -- Convert to standardized effort unit: fisher-hours
    {{ standardize_effort('num_fishers', 'effort_hours', 'fishing_method') }} as standardized_effort,
    case
      when num_fishers <= 0 then false
      when num_fishers > 200 then false  -- unrealistic
      else true
    end as fisher_count_valid,
    case
      when effort_hours <= 0 then false
      when effort_hours > 24 then false  -- more than one day
      else true
    end as effort_hours_valid
  from raw_effort
),

-- Validate effort data
validate_effort as (
  select
    id,
    submission_date,
    village_name,
    num_boats,
    num_fishers,
    effort_hours,
    standardized_effort,
    fishing_method,
    extracted_at,
    loaded_at,
    case
      when not fisher_count_valid then 'invalid_fisher_count'
      when not effort_hours_valid then 'invalid_effort_hours'
      when standardized_effort < {{ var('min_effort_threshold') }} then 'minimal_effort'
      when village_name is null then 'missing_village'
      when submission_date > current_date then 'future_date'
      else 'valid'
    end as validation_status
  from standardize_effort
)

select
  id,
  submission_date,
  village_name,
  num_boats,
  num_fishers,
  effort_hours,
  standardized_effort,
  fishing_method,
  validation_status,
  extracted_at,
  loaded_at,
  current_timestamp as dbt_loaded_at
from validate_effort
where validation_status in ('valid', 'minimal_effort')  -- keep minimal effort for aggregation but flag it
