{% macro flag_anomalies(value_col, threshold_stddev=3) %}
  {%- if execute -%}
    -- Flag values > N standard deviations from mean (outlier detection)
    case
      when abs({{ value_col }} - avg({{ value_col }}) over ())
           > {{ threshold_stddev }} * stddev({{ value_col }}) over ()
      then true
      else false
    end
  {%- endif -%}
{% endmacro %}
