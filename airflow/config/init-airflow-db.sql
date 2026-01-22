-- Initialize Airflow PostgreSQL database with CoastalPulse schema references
-- This runs automatically when the container starts

-- Create CoastalPulse schemas (already done in main setup, but safe to reference)
CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS audit;
CREATE SCHEMA IF NOT EXISTS analytics;

-- Grant Airflow user access to CoastalPulse tables
GRANT USAGE ON SCHEMA raw TO airflow;
GRANT USAGE ON SCHEMA audit TO airflow;
GRANT USAGE ON SCHEMA analytics TO airflow;

GRANT SELECT ON ALL TABLES IN SCHEMA raw TO airflow;
GRANT SELECT ON ALL TABLES IN SCHEMA audit TO airflow;
GRANT SELECT ON ALL TABLES IN SCHEMA analytics TO airflow;

-- Log initialization
DO $$
BEGIN
  RAISE NOTICE 'CoastalPulse Airflow database initialized at %', NOW();
END $$;
