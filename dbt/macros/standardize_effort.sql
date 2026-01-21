{% macro standardize_effort(fisher_col, effort_hours_col, method_col) %}
  {%- set effort_unit_mapping = {
    'hand_line': 1.0,
    'net': 0.8,
    'trap': 0.6,
    'other': 1.0
  } -%}
  
  -- Standardize effort to fisher-hours
  -- Different methods have different efficiency, so we normalize
  case
    when lower({{ method_col }}) = 'hand_line' then {{ fisher_col }} * {{ effort_hours_col }} * 1.0
    when lower({{ method_col }}) = 'net' then {{ fisher_col }} * {{ effort_hours_col }} * 0.8
    when lower({{ method_col }}) = 'trap' then {{ fisher_col }} * {{ effort_hours_col }} * 0.6
    else {{ fisher_col }} * {{ effort_hours_col }} * 1.0
  end
{% endmacro %}
