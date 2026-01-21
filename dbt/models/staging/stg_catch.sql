{{
  config(
    description="Standardized catch data from raw ingestion. Cleans, validates, and normalizes species names.",
    tags=["daily"]
  )
}}

with raw_catch as (
  select
    id,
    submission_date,
    village_name,
    fisher_name,
    species_name,
    catch_kg,
    catch_count,
    gear_type,
    _airbyte_extracted_at as extracted_at,
    _airbyte_loaded_at as loaded_at
  from {{ source('raw', 'raw_catch') }}
  where submission_date is not null
),

-- Standardize species names using lookup table
standardize_species as (
  select
    rc.*,
    coalesce(sl.standardized_name, rc.species_name) as species_standardized,
    case
      when sl.standardized_name is not null then true
      else false
    end as species_matched
  from raw_catch rc
  left join {{ ref('seed_species_lookup') }} sl
    on lower(trim(rc.species_name)) = lower(trim(sl.raw_species_name))
),

-- Validate catch values
validate_catch as (
  select
    id,
    submission_date,
    village_name,
    fisher_name,
    species_name,
    species_standardized,
    species_matched,
    catch_kg,
    catch_count,
    gear_type,
    extracted_at,
    loaded_at,
    -- Flag data quality issues
    case
      when catch_kg <= 0 then false
      when catch_kg > 500 then false  -- likely data entry error
      else true
    end as catch_kg_valid,
    case
      when catch_count < 0 then false
      when catch_count > 10000 then false  -- unrealistic
      else true
    end as catch_count_valid,
    -- Row-level validation
    case
      when catch_kg <= 0 then 'invalid_catch_kg'
      when catch_count < 0 then 'invalid_catch_count'
      when not species_matched then 'species_not_standardized'
      when village_name is null then 'missing_village'
      when submission_date > current_date then 'future_date'
      else 'valid'
    end as validation_status
  from standardize_species
)

select
  id,
  submission_date,
  village_name,
  fisher_name,
  species_standardized as species_name,
  species_matched,
  catch_kg,
  catch_count,
  gear_type,
  validation_status,
  extracted_at,
  loaded_at,
  current_timestamp as dbt_loaded_at
from validate_catch
where validation_status = 'valid'  -- only load valid records
