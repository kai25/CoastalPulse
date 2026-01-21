{{
  config(
    description="Daily computed KPIs (CPUE, effort, species diversity)",
    materialized='table',
    schema='marts',
    tags=["daily", "kpi"]
  )
}}

with fact_catch_effort as (
  select * from {{ ref('fact_catch_effort') }}
),

daily_aggregates as (
  select
    submission_date,
    village_name,
    species_name,
    fishing_method,
    -- Catch metrics
    sum(catch_kg) as total_catch_kg,
    sum(catch_count) as total_catch_count,
    count(distinct catch_id) as catch_submissions,
    -- Effort metrics
    sum(standardized_effort) as total_standardized_effort,
    sum(num_boats) as total_boats,
    sum(num_fishers) as total_fishers,
    sum(effort_hours) as total_effort_hours,
    count(distinct effort_id) as effort_submissions
  from fact_catch_effort
  where submission_date is not null
  group by submission_date, village_name, species_name, fishing_method
),

-- Compute CPUE and other KPIs
kpi_calculations as (
  select
    submission_date,
    village_name,
    species_name,
    fishing_method,
    total_catch_kg,
    total_catch_count,
    catch_submissions,
    total_standardized_effort,
    total_boats,
    total_fishers,
    total_effort_hours,
    effort_submissions,
    -- CPUE = kg / standardized effort
    case
      when total_standardized_effort > 0
      then round(total_catch_kg / total_standardized_effort, 2)
      else null
    end as cpue_kg_per_effort,
    -- CPUE by count
    case
      when total_standardized_effort > 0
      then round(total_catch_count / total_standardized_effort, 2)
      else null
    end as catch_count_per_effort,
    -- Mean weight per fish
    case
      when total_catch_count > 0
      then round(total_catch_kg / total_catch_count, 3)
      else null
    end as mean_weight_kg,
    -- Effort per fisher
    case
      when total_fishers > 0
      then round(total_standardized_effort / total_fishers, 2)
      else null
    end as effort_per_fisher,
    current_timestamp as dbt_loaded_at
  from daily_aggregates
)

select * from kpi_calculations
