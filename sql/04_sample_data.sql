-- ============================================================================
-- CoastalPulse Sample Data
-- ============================================================================
-- Test data for development and testing
-- ============================================================================

-- Disable triggers temporarily to avoid audit entries during seed
alter table raw.raw_catch disable trigger trg_audit_raw_catch;
alter table raw.raw_effort disable trigger trg_audit_raw_effort;

-- Clear existing data (for idempotency)
delete from raw.raw_catch where _airbyte_extracted_at is null or _airbyte_extracted_at < current_date - interval '30 days';
delete from raw.raw_effort where _airbyte_extracted_at is null or _airbyte_extracted_at < current_date - interval '30 days';

-- ============================================================================
-- Sample Catch Data (last 30 days)
-- ============================================================================

insert into raw.raw_catch (
  submission_date, village_name, fisher_name, fisher_id,
  species_name, catch_kg, catch_count, gear_type, notes,
  _airbyte_extracted_at, _airbyte_loaded_at, ingestion_source
) values
-- Week 1
('2025-12-25', 'Village A', 'John Silva', 'fisher_001', 'trevally', 45.5, 23, 'net', 'Good catch after storm', 
  now() - interval '30 days', now() - interval '30 days', 'kobo'),
('2025-12-25', 'Village A', 'Maria Costa', 'fisher_002', 'grouper', 22.3, 8, 'trap', 'Traps check in AM', 
  now() - interval '30 days', now() - interval '30 days', 'kobo'),
('2025-12-25', 'Village B', 'Ali Hassan', 'fisher_003', 'mackerel', 78.5, 245, 'net', 'Large school observed', 
  now() - interval '30 days', now() - interval '30 days', 'kobo'),

-- Week 2
('2025-12-28', 'Village A', 'John Silva', 'fisher_001', 'snapper', 18.7, 12, 'line', 'Hand line effort', 
  now() - interval '27 days', now() - interval '27 days', 'kobo'),
('2025-12-28', 'Village B', 'Ali Hassan', 'fisher_003', 'mackerel', 62.1, 195, 'net', 'Average day', 
  now() - interval '27 days', now() - interval '27 days', 'kobo'),
('2025-12-28', 'Village C', 'Sofia Santos', 'fisher_004', 'trevally', 35.2, 18, 'net', 'Early return', 
  now() - interval '27 days', now() - interval '27 days', 'kobo'),

-- Week 3
('2025-12-31', 'Village A', 'Maria Costa', 'fisher_002', 'octopus', 12.8, 5, 'trap', 'Holiday catch', 
  now() - interval '24 days', now() - interval '24 days', 'kobo'),
('2025-12-31', 'Village B', 'Ali Hassan', 'fisher_003', 'mackerel', 71.4, 225, 'net', 'End of year push', 
  now() - interval '24 days', now() - interval '24 days', 'kobo'),
('2025-12-31', 'Village D', 'Thomas Green', 'fisher_005', 'snapper', 28.5, 19, 'line', 'Good lines day', 
  now() - interval '24 days', now() - interval '24 days', 'kobo'),

-- Week 4
('2026-01-04', 'Village A', 'John Silva', 'fisher_001', 'trevally', 52.1, 26, 'net', 'New year fishing', 
  now() - interval '20 days', now() - interval '20 days', 'kobo'),
('2026-01-04', 'Village C', 'Sofia Santos', 'fisher_004', 'grouper', 19.8, 7, 'trap', 'Busy traps', 
  now() - interval '20 days', now() - interval '20 days', 'kobo'),

-- Week 5
('2026-01-10', 'Village A', 'Maria Costa', 'fisher_002', 'mackerel', 41.2, 156, 'net', 'Mid-week catch', 
  now() - interval '14 days', now() - interval '14 days', 'kobo'),
('2026-01-10', 'Village B', 'Ali Hassan', 'fisher_003', 'snapper', 26.3, 18, 'line', 'Line day', 
  now() - interval '14 days', now() - interval '14 days', 'kobo'),
('2026-01-10', 'Village E', 'Kumaran Nair', 'fisher_006', 'crab', 15.5, 28, 'trap', 'Crab traps productive', 
  now() - interval '14 days', now() - interval '14 days', 'kobo'),

-- Week 6
('2026-01-15', 'Village A', 'John Silva', 'fisher_001', 'squid', 8.9, 12, 'jig', 'Jigging effort', 
  now() - interval '9 days', now() - interval '9 days', 'kobo'),
('2026-01-15', 'Village B', 'Ali Hassan', 'fisher_003', 'trevally', 39.2, 21, 'net', 'Back to trevally', 
  now() - interval '9 days', now() - interval '9 days', 'kobo'),

-- Recent (last week)
('2026-01-19', 'Village A', 'Maria Costa', 'fisher_002', 'grouper', 24.5, 9, 'trap', 'Recent trap success', 
  now() - interval '3 days', now() - interval '3 days', 'kobo'),
('2026-01-19', 'Village C', 'Sofia Santos', 'fisher_004', 'mackerel', 67.8, 212, 'net', 'Large net catch', 
  now() - interval '3 days', now() - interval '3 days', 'kobo'),
('2026-01-20', 'Village B', 'Ali Hassan', 'fisher_003', 'snapper', 31.2, 22, 'line', 'Latest entry', 
  now() - interval '2 days', now() - interval '2 days', 'kobo'),
('2026-01-20', 'Village E', 'Kumaran Nair', 'fisher_006', 'prawn', 5.2, 120, 'trap', 'Shrimp traps', 
  now() - interval '2 days', now() - interval '2 days', 'kobo'),
('2026-01-21', 'Village A', 'John Silva', 'fisher_001', 'trevally', 48.3, 24, 'net', 'Today catch', 
  now() - interval '1 day', now() - interval '1 day', 'kobo');

-- ============================================================================
-- Sample Effort Data (last 30 days)
-- ============================================================================

insert into raw.raw_effort (
  submission_date, village_name, num_boats, num_fishers,
  effort_hours, fishing_method, location_description, weather_condition, notes,
  _airbyte_extracted_at, _airbyte_loaded_at, ingestion_source
) values
-- Week 1
('2025-12-25', 'Village A', 3, 6, 8.5, 'net', 'North reef', 'Calm', 'Post-storm fishing',
  now() - interval '30 days', now() - interval '30 days', 'kobo'),
('2025-12-25', 'Village B', 5, 12, 10.2, 'net', 'Central grounds', 'Calm', 'Good conditions',
  now() - interval '30 days', now() - interval '30 days', 'kobo'),

-- Week 2
('2025-12-28', 'Village A', 2, 4, 6.5, 'line', 'South point', 'Breezy', 'Light effort',
  now() - interval '27 days', now() - interval '27 days', 'kobo'),
('2025-12-28', 'Village B', 4, 9, 9.8, 'net', 'Central grounds', 'Moderate', 'Regular day',
  now() - interval '27 days', now() - interval '27 days', 'kobo'),
('2025-12-28', 'Village C', 3, 7, 8.0, 'net', 'East area', 'Calm', 'Standard effort',
  now() - interval '27 days', now() - interval '27 days', 'kobo'),

-- Week 3
('2025-12-31', 'Village A', 2, 5, 5.5, 'trap', 'Various', 'Calm', 'Holiday reduced effort',
  now() - interval '24 days', now() - interval '24 days', 'kobo'),
('2025-12-31', 'Village B', 5, 11, 10.5, 'net', 'Central grounds', 'Calm', 'Holiday push',
  now() - interval '24 days', now() - interval '24 days', 'kobo'),
('2025-12-31', 'Village D', 2, 4, 7.0, 'line', 'South point', 'Moderate', 'End year',
  now() - interval '24 days', now() - interval '24 days', 'kobo'),

-- Week 4
('2026-01-04', 'Village A', 4, 8, 9.0, 'net', 'North reef', 'Calm', 'New year',
  now() - interval '20 days', now() - interval '20 days', 'kobo'),
('2026-01-04', 'Village C', 2, 5, 6.5, 'trap', 'Various', 'Breezy', 'Moderate effort',
  now() - interval '20 days', now() - interval '20 days', 'kobo'),

-- Week 5
('2026-01-10', 'Village A', 2, 4, 7.2, 'net', 'South area', 'Calm', 'Mid-week',
  now() - interval '14 days', now() - interval '14 days', 'kobo'),
('2026-01-10', 'Village B', 3, 6, 8.5, 'line', 'South point', 'Moderate', 'Line day',
  now() - interval '14 days', now() - interval '14 days', 'kobo'),
('2026-01-10', 'Village E', 2, 5, 7.0, 'trap', 'Various', 'Calm', 'Productive traps',
  now() - interval '14 days', now() - interval '14 days', 'kobo'),

-- Week 6
('2026-01-15', 'Village A', 3, 6, 8.8, 'jig', 'Deep area', 'Calm', 'Jigging specialist',
  now() - interval '9 days', now() - interval '9 days', 'kobo'),
('2026-01-15', 'Village B', 4, 9, 9.5, 'net', 'Central grounds', 'Calm', 'Strong effort',
  now() - interval '9 days', now() - interval '9 days', 'kobo'),

-- Recent
('2026-01-19', 'Village A', 2, 5, 6.2, 'trap', 'Various', 'Breezy', 'Recent trap day',
  now() - interval '3 days', now() - interval '3 days', 'kobo'),
('2026-01-19', 'Village C', 4, 9, 9.5, 'net', 'East area', 'Calm', 'Good conditions',
  now() - interval '3 days', now() - interval '3 days', 'kobo'),
('2026-01-20', 'Village B', 3, 7, 8.0, 'line', 'South point', 'Moderate', 'Latest effort',
  now() - interval '2 days', now() - interval '2 days', 'kobo'),
('2026-01-20', 'Village E', 2, 5, 6.5, 'trap', 'Various', 'Calm', 'Shrimp traps',
  now() - interval '2 days', now() - interval '2 days', 'kobo'),
('2026-01-21', 'Village A', 3, 7, 8.2, 'net', 'North reef', 'Calm', 'Today effort',
  now() - interval '1 day', now() - interval '1 day', 'kobo');

-- Re-enable triggers
alter table raw.raw_catch enable trigger trg_audit_raw_catch;
alter table raw.raw_effort enable trigger trg_audit_raw_effort;

-- Approve first batch of data for dashboard
update audit.approval_workflow
set status = 'approved', approved_by = 'admin', approved_at = current_timestamp
where created_at < current_date - interval '10 days'
  and status = 'draft';

-- ============================================================================
-- Summary Statistics
-- ============================================================================

select 'Sample Data Summary' as report;
select count(*) as total_catch_submissions from raw.raw_catch;
select count(*) as total_effort_submissions from raw.raw_effort;
select count(*) as audit_log_entries from audit.audit_log;
select status, count(*) from audit.approval_workflow group by status;
