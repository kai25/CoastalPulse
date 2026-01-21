{{
  config(
    description="Daily CPUE metrics ready for dashboard visualization",
    materialized='table',
    schema='marts',
    tags=["daily", "dashboard"]
  )
}}

with fact_kpis as (
  select * from {{ ref('fact_kpis_daily') }}
),

-- Join with dimension tables for full context
enriched as (
  select
    fk.submission_date,
    dd.date_id,
    dd.year,
    dd.month,
    dd.quarter,
    dd.week,
    dd.year_month,
    dd.year_week,
    fk.village_name,
    dv.village_id,
    fk.species_name,
    ds.species_id,
    ds.species_group,
    fk.fishing_method,
    fk.total_catch_kg,
    fk.total_catch_count,
    fk.total_standardized_effort,
    fk.cpue_kg_per_effort,
    fk.catch_count_per_effort,
    fk.mean_weight_kg,
    fk.total_boats,
    fk.total_fishers,
    fk.effort_per_fisher,
    -- Flag anomalies for alerting
    case
      when fk.cpue_kg_per_effort is null then 'no_effort_data'
      when fk.cpue_kg_per_effort = 0 then 'zero_catch'
      else 'normal'
    end as anomaly_flag,
    fk.dbt_loaded_at
  from fact_kpis fk
  left join {{ ref('dim_date') }} dd on fk.submission_date = dd.date_day
  left join {{ ref('dim_village') }} dv on fk.village_name = dv.village_name
  left join {{ ref('dim_species') }} ds on fk.species_name = ds.species_name
)

select * from enriched
order by submission_date desc, village_name, species_name
