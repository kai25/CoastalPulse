{{
  config(
    description="Calendar dimension table for time-based analysis",
    materialized='table',
    schema='marts'
  )
}}

with date_spine as (
  -- Generate dates from 2020 to 2030
  {{ dbt_utils.date_spine(
    datepart="day",
    start_date="'2020-01-01'",
    end_date="'2030-12-31'"
  ) }}
),

calendar as (
  select
    date_day as date_id,
    date_day,
    extract(year from date_day) as year,
    extract(month from date_day) as month,
    extract(quarter from date_day) as quarter,
    extract(week from date_day) as week,
    extract(dayofweek from date_day) as day_of_week,
    extract(day from date_day) as day_of_month,
    to_char(date_day, 'YYYY-MM') as year_month,
    to_char(date_day, 'YYYY-Www') as year_week,
    case
      when extract(month from date_day) in (1, 2, 3) then 'Q1'
      when extract(month from date_day) in (4, 5, 6) then 'Q2'
      when extract(month from date_day) in (7, 8, 9) then 'Q3'
      else 'Q4'
    end as quarter_name,
    case
      when extract(dayofweek from date_day) = 0 then 'Sunday'
      when extract(dayofweek from date_day) = 1 then 'Monday'
      when extract(dayofweek from date_day) = 2 then 'Tuesday'
      when extract(dayofweek from date_day) = 3 then 'Wednesday'
      when extract(dayofweek from date_day) = 4 then 'Thursday'
      when extract(dayofweek from date_day) = 5 then 'Friday'
      else 'Saturday'
    end as day_of_week_name,
    case
      when extract(dayofweek from date_day) in (0, 6) then true
      else false
    end as is_weekend,
    current_timestamp as dbt_loaded_at
  from date_spine
)

select * from calendar
