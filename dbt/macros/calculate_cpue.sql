{% macro calculate_cpue(catch_col, effort_col) %}
  {%- if execute -%}
    -- Calculate CPUE (catch per unit effort)
    -- Handles zero/null effort gracefully
    case
      when {{ effort_col }} > 0
      then {{ catch_col }} / {{ effort_col }}
      else null
    end
  {%- endif -%}
{% endmacro %}
