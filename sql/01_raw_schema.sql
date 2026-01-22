-- ============================================================================
-- CoastalPulse Raw Data Schema
-- ============================================================================
-- Raw tables for community fisheries data ingestion
-- Data flow: KoboToolbox/Forms → raw_catch, raw_effort
-- ============================================================================

-- Create raw schema
create schema if not exists raw;

-- ============================================================================
-- Raw Catch Table
-- ============================================================================
-- Stores daily catch submissions from fishers
-- Source: KoboToolbox daily catch form
-- Update frequency: Daily (late afternoon)

create table if not exists raw.raw_catch (
  id serial primary key,
  submission_id uuid unique not null default gen_random_uuid(),
  submission_date date not null,
  village_name varchar(255) not null,
  fisher_name varchar(255),
  fisher_id varchar(100),
  species_name varchar(255) not null,
  catch_kg numeric(10, 2) not null,
  catch_count integer,
  gear_type varchar(100),
  notes text,
  -- Ingestion metadata
  _airbyte_extracted_at timestamp with time zone,
  _airbyte_loaded_at timestamp with time zone,
  created_at timestamp with time zone default current_timestamp,
  updated_at timestamp with time zone default current_timestamp,
  ingestion_source varchar(50) default 'kobo'  -- source: kobo, forms, manual
);

create index idx_raw_catch_date on raw.raw_catch(submission_date);
create index idx_raw_catch_village on raw.raw_catch(village_name);
create index idx_raw_catch_species on raw.raw_catch(species_name);
create index idx_raw_catch_fisher on raw.raw_catch(fisher_id);

comment on table raw.raw_catch is 'Daily catch submissions from community fishers. Raw, unvalidated data.';
comment on column raw.raw_catch.submission_id is 'Unique identifier for audit trail linking';
comment on column raw.raw_catch.submission_date is 'Date of fishing activity (not submission date)';
comment on column raw.raw_catch.catch_kg is 'Total catch weight in kg';

-- ============================================================================
-- Raw Effort Table
-- ============================================================================
-- Stores daily fishing effort data (boats, fishers, hours)
-- Source: KoboToolbox daily effort form
-- Can be same submission as catch or separate

create table if not exists raw.raw_effort (
  id serial primary key,
  submission_id uuid unique not null default gen_random_uuid(),
  submission_date date not null,
  village_name varchar(255) not null,
  num_boats integer,
  num_fishers integer,
  effort_hours numeric(10, 2),
  fishing_method varchar(100),
  location_description varchar(255),
  weather_condition varchar(100),
  notes text,
  -- Ingestion metadata
  _airbyte_extracted_at timestamp with time zone,
  _airbyte_loaded_at timestamp with time zone,
  created_at timestamp with time zone default current_timestamp,
  updated_at timestamp with time zone default current_timestamp,
  ingestion_source varchar(50) default 'kobo'
);

create index idx_raw_effort_date on raw.raw_effort(submission_date);
create index idx_raw_effort_village on raw.raw_effort(village_name);
create index idx_raw_effort_method on raw.raw_effort(fishing_method);

comment on table raw.raw_effort is 'Daily fishing effort data (boats, fishers, hours). Raw, unvalidated data.';
comment on column raw.raw_effort.submission_id is 'Unique identifier for audit trail linking';
comment on column raw.raw_effort.effort_hours is 'Total hours of fishing effort on submission_date';

-- ============================================================================
-- Analytics Schema (for dbt output)
-- ============================================================================

create schema if not exists analytics;

-- Staging tables (views from dbt)
create schema if not exists analytics.staging;

-- Intermediate tables
create schema if not exists analytics.intermediate;

-- Marts (facts, dimensions, summary)
create schema if not exists analytics.marts;

-- ============================================================================
-- Seed Data Schema (for reference lookups)
-- ============================================================================

create schema if not exists analytics.seed_data;
