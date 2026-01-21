{{
  config(
    description="Weekly aggregated KPIs for dashboards and insight generation",
    materialized='table',
    schema='marts',
    tags=["weekly", "dashboard", "insights"]
  )
}}

with cpue_daily as (
  select * from {{ ref('mart_cpue_daily') }}
),

weekly_aggregates as (
  select
    year_week,
    year,
    month,
    quarter,
    week,
    village_name,
    village_id,
    species_name,
    species_id,
    species_group,
    fishing_method,
    -- Weekly aggregates
    sum(total_catch_kg) as weekly_catch_kg,
    sum(total_catch_count) as weekly_catch_count,
    avg(cpue_kg_per_effort) as avg_cpue_kg_per_effort,
    min(cpue_kg_per_effort) as min_cpue_kg_per_effort,
    max(cpue_kg_per_effort) as max_cpue_kg_per_effort,
    sum(total_standardized_effort) as weekly_standardized_effort,
    sum(total_boats) as weekly_boats,
    sum(total_fishers) as weekly_fishers,
    avg(mean_weight_kg) as avg_mean_weight_kg,
    count(distinct submission_date) as days_with_data,
    -- Fishing pressure metric
    case
      when sum(total_standardized_effort) > 0
      then round(sum(total_catch_kg) / sum(total_standardized_effort), 2)
      else null
    end as weekly_cpue_kg_per_effort
  from cpue_daily
  where submission_date is not null
  group by year_week, year, month, quarter, week, village_name, village_id, species_name, species_id, species_group, fishing_method
),

-- Compute week-over-week changes for trend analysis
with_trends as (
  select
    wa.*,
    lag(avg_cpue_kg_per_effort) over (
      partition by village_name, species_name, fishing_method
      order by year_week
    ) as prev_week_avg_cpue,
    case
      when lag(avg_cpue_kg_per_effort) over (
        partition by village_name, species_name, fishing_method
        order by year_week
      ) is not null
      and lag(avg_cpue_kg_per_effort) over (
        partition by village_name, species_name, fishing_method
        order by year_week
      ) > 0
      then round(
        ((avg_cpue_kg_per_effort - lag(avg_cpue_kg_per_effort) over (
          partition by village_name, species_name, fishing_method
          order by year_week
        )) / lag(avg_cpue_kg_per_effort) over (
          partition by village_name, species_name, fishing_method
          order by year_week
        )), 3)
      else null
    end as cpue_pct_change_wow,
    current_timestamp as dbt_loaded_at
  from weekly_aggregates
)

select * from with_trends
order by year_week desc, village_name, species_name
