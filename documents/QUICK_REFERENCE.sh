#!/bin/bash
# CoastalPulse Database Quick Reference
# Common commands for development & operations

# ============================================================================
# SETUP
# ============================================================================

# 1. Install dependencies
pip install psycopg2-binary

# 2. Initialize database (interactive)
python scripts/setup_db.py

# 3. From .env file
cp .env.example .env  # edit credentials
python scripts/setup_db.py --env .env

# 4. Verify setup
psql -h localhost -U postgres -d coastalpulse -c "select * from audit.approval_dashboard;"

# ============================================================================
# CREATE APPLICATION USERS (as postgres superuser)
# ============================================================================

createuser -P coastalpulse_viewer
createuser -P coastalpulse_editor
createuser -P coastalpulse_reviewer
createuser -P coastalpulse_admin

# Grant roles
psql -d coastalpulse -c "grant coastalpulse_viewer to coastalpulse_viewer;"
psql -d coastalpulse -c "grant coastalpulse_editor to coastalpulse_editor;"
psql -d coastalpulse -c "grant coastalpulse_reviewer to coastalpulse_reviewer;"
psql -d coastalpulse -c "grant coastalpulse_admin to coastalpulse_admin;"

# ============================================================================
# CONNECT AS DIFFERENT ROLES
# ============================================================================

psql -h localhost -U coastalpulse_viewer -d coastalpulse      # Viewer (read dashboards)
psql -h localhost -U coastalpulse_editor -d coastalpulse      # Editor (submit data)
psql -h localhost -U coastalpulse_reviewer -d coastalpulse    # Reviewer (approve)
psql -h localhost -U coastalpulse_admin -d coastalpulse       # Admin (full access)

# ============================================================================
# AUDIT TRAIL QUERIES
# ============================================================================

# Pending approvals (work queue for reviewer)
psql -U coastalpulse_admin -d coastalpulse -c \
  "select * from audit.pending_approvals order by created_at asc;"

# Recent changes (last 100)
psql -U coastalpulse_admin -d coastalpulse -c \
  "select * from audit.recent_changes;"

# Approval dashboard (status summary)
psql -U coastalpulse_admin -d coastalpulse -c \
  "select * from audit.approval_dashboard;"

# Changes by user
psql -U coastalpulse_admin -d coastalpulse -c \
  "select changed_by, operation, count(*) from audit.audit_log group by changed_by, operation order by count(*) desc;"

# Changes on specific date
psql -U coastalpulse_admin -d coastalpulse -c \
  "select * from audit.audit_log where date(changed_at) = '2026-01-21' order by changed_at desc;"

# Change history for specific record
psql -U coastalpulse_admin -d coastalpulse -c \
  "select changed_at, operation, changed_by, change_summary from audit.audit_log where table_name='raw.raw_catch' and record_id=5 order by changed_at;"

# ============================================================================
# APPROVAL WORKFLOW
# ============================================================================

# Approve a single record
psql -U coastalpulse_reviewer -d coastalpulse -c \
  "select audit.approve_catch_record(5, 'reviewer_name', 'Data verified in field');"

# Approve all drafts from today
psql -U coastalpulse_reviewer -d coastalpulse << EOF
  select audit.approve_catch_record(aw.record_id, 'reviewer_name', 'Batch approved')
  from audit.approval_workflow aw
  where aw.table_name = 'raw.raw_catch'
    and aw.status = 'draft'
    and date(aw.created_at) = current_date;
EOF

# Reject a record (with feedback)
psql -U coastalpulse_reviewer -d coastalpulse -c \
  "select audit.reject_record('raw.raw_catch', 5, 'reviewer_name', 'Check with fisher - weight seems high');"

# Check approval status of a record
psql -U coastalpulse_admin -d coastalpulse -c \
  "select * from audit.approval_workflow where table_name='raw.raw_catch' and record_id=5;"

# ============================================================================
# DATA QUALITY
# ============================================================================

# Count records by approval status
psql -U coastalpulse_admin -d coastalpulse -c \
  "select status, count(*) from audit.approval_workflow group by status;"

# Find records with multiple edits (data quality check)
psql -U coastalpulse_admin -d coastalpulse << EOF
  select al.record_id, count(*) as edit_count
  from audit.audit_log al
  where al.table_name = 'raw.raw_catch'
  group by al.record_id
  having count(*) > 3
  order by edit_count desc;
EOF

# Find outlier catch values (>3 std dev)
psql -U coastalpulse_viewer -d coastalpulse << EOF
  with stats as (
    select avg(catch_kg) as mean, stddev(catch_kg) as std
    from raw.raw_catch
    where exists (
      select 1 from audit.approval_workflow
      where table_name='raw.raw_catch' and record_id=raw.raw_catch.id and status='approved'
    )
  )
  select rc.id, rc.catch_kg, ((rc.catch_kg - stats.mean) / stats.std) as z_score
  from raw.raw_catch rc, stats
  where exists (
    select 1 from audit.approval_workflow
    where table_name='raw.raw_catch' and record_id=rc.id and status='approved'
  )
  and abs((rc.catch_kg - stats.mean) / stats.std) > 3
  order by z_score desc;
EOF

# ============================================================================
# TEST DATA INSERTION
# ============================================================================

# Insert test catch data (as editor)
psql -U coastalpulse_editor -d coastalpulse << EOF
  insert into raw.raw_catch (
    submission_date, village_name, fisher_name, fisher_id,
    species_name, catch_kg, catch_count, gear_type
  ) values (
    current_date, 'Test Village', 'Test Fisher', 'test_001',
    'trevally', 45.5, 23, 'net'
  );
EOF

# See your own draft (as editor)
psql -U coastalpulse_editor -d coastalpulse -c \
  "select * from raw.raw_catch order by created_at desc limit 5;"

# Try to see other editor's draft (will fail RLS)
# [Connects as different editor user]

# ============================================================================
# DASHBOARD QUERIES (approved data only)
# ============================================================================

# Daily catch summary (what dashboards should query)
psql -U coastalpulse_viewer -d coastalpulse << EOF
  select
    rc.submission_date,
    rc.village_name,
    rc.species_name,
    sum(rc.catch_kg) as total_kg,
    count(*) as records
  from raw.raw_catch rc
  where exists (
    select 1 from audit.approval_workflow
    where table_name='raw.raw_catch' and record_id=rc.id and status='approved'
  )
  group by rc.submission_date, rc.village_name, rc.species_name
  order by rc.submission_date desc;
EOF

# Weekly CPUE (if analytics.marts available)
psql -U coastalpulse_viewer -d coastalpulse -c \
  "select * from analytics.marts.mart_kpis_weekly order by year_week desc limit 20;"

# ============================================================================
# MONITORING & TROUBLESHOOTING
# ============================================================================

# Check current user's role
psql -U coastalpulse_admin -d coastalpulse -c \
  "select audit.current_user_role();"

# List all RLS policies
psql -U postgres -d coastalpulse -c \
  "select schemaname, tablename, policyname, cmd from pg_policies order by schemaname, tablename;"

# Check table sizes
psql -U postgres -d coastalpulse << EOF
  select
    schemaname,
    tablename,
    pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as size
  from pg_tables
  where schemaname in ('raw', 'audit', 'analytics')
  order by pg_total_relation_size(schemaname||'.'||tablename) desc;
EOF

# Check audit_log growth (monitor size)
psql -U postgres -d coastalpulse -c \
  "select count(*) as audit_entries, date_trunc('day', max(changed_at)) as latest_change from audit.audit_log;"

# Get current connections
psql -U postgres -d coastalpulse -c \
  "select usename, application_name, state from pg_stat_activity where datname='coastalpulse';"

# ============================================================================
# MAINTENANCE
# ============================================================================

# Vacuum & analyze (maintenance)
psql -U postgres -d coastalpulse -c "vacuum analyze;"

# Reindex audit tables (if they grow large)
psql -U postgres -d coastalpulse << EOF
  reindex index concurrently idx_audit_log_table;
  reindex index concurrently idx_audit_log_record;
  reindex index concurrently idx_audit_log_date;
EOF

# Archive old audit entries (example: keep only last 1 year)
psql -U postgres -d coastalpulse -c \
  "delete from audit.audit_log where changed_at < current_date - interval '1 year';"

# ============================================================================
# DBT INTEGRATION
# ============================================================================

# After schema is set up, run dbt
cd dbt

# Install dependencies
dbt deps

# Test connection
dbt debug

# Run transformations (staging + marts)
dbt run

# Run tests
dbt test

# Generate documentation
dbt docs generate
dbt docs serve

# Full pipeline (run + test + docs)
dbt build

# ============================================================================
# USEFUL ONE-LINERS
# ============================================================================

# Quick check: approval dashboard
alias coast_approvals='psql -U coastalpulse_admin -d coastalpulse -c "select * from audit.approval_dashboard;"'

# Check pending work
alias coast_pending='psql -U coastalpulse_admin -d coastalpulse -c "select * from audit.pending_approvals order by created_at asc limit 20;"'

# Show recent changes
alias coast_recent='psql -U coastalpulse_admin -d coastalpulse -c "select changed_at, table_name, changed_by, operation from audit.audit_log order by changed_at desc limit 50;"'

# Count approved vs draft
alias coast_status='psql -U coastalpulse_admin -d coastalpulse -c "select status, count(*) from audit.approval_workflow group by status;"'

# ============================================================================
# DEBUGGING RLS ISSUES
# ============================================================================

# Enable RLS logging (admin only)
psql -U postgres -d coastalpulse << EOF
  alter system set log_statement = 'all';
  select pg_reload_conf();
EOF

# Check which policies apply to a table
psql -U postgres -d coastalpulse -c \
  "select tablename, policyname, cmd from pg_policies where tablename='raw_catch' order by policyname;"

# Test RLS as specific user (in transaction)
psql -U coastalpulse_editor -d coastalpulse << EOF
  begin;
  set role coastalpulse_editor;
  select count(*) from raw.raw_catch;
  rollback;
EOF

# ============================================================================
# BACKUP & RESTORE
# ============================================================================

# Backup database
pg_dump -h localhost -U postgres -d coastalpulse > backup_coastalpulse.sql

# Backup specific schema (audit only)
pg_dump -h localhost -U postgres -d coastalpulse -n audit > backup_audit_schema.sql

# Restore (careful!)
psql -h localhost -U postgres -d coastalpulse < backup_coastalpulse.sql

# List backups
ls -lah backup_*.sql
