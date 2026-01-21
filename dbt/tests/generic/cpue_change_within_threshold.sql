-- Generic test for checking significant week-over-week changes in CPUE
-- Usage: select * from {{ ref('mart_kpis_weekly') }} where cpue_pct_change_wow > 0.3

{% test cpue_change_within_threshold(model, column_name, threshold=0.50) %}

select *
from {{ model }}
where abs({{ column_name }}) > {{ threshold }}
  and {{ column_name }} is not null
  and days_with_data >= 5  -- only flag if we have good data coverage

{% endtest %}
