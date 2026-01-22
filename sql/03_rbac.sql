-- ============================================================================
-- CoastalPulse Role-Based Access Control (RBAC)
-- ============================================================================
-- Implements Postgres roles and Row-Level Security (RLS) for multi-tenant
-- data collaboration with role-based access control:
--
--   - viewer:   Read dashboards only (approved data)
--   - editor:   Submit & edit data (but only draft records)
--   - reviewer: Review & approve submissions
--   - admin:    Full access, manage users & settings
-- ============================================================================

-- ============================================================================
-- Create Database Roles
-- ============================================================================

-- Viewer: Can read approved data and dashboards only
do $$
begin
  if not exists (select 1 from pg_roles where rolname = 'coastalpulse_viewer') then
    create role coastalpulse_viewer;
  end if;
end
$$;

-- Editor: Can submit, edit own draft data
do $$
begin
  if not exists (select 1 from pg_roles where rolname = 'coastalpulse_editor') then
    create role coastalpulse_editor;
  end if;
end
$$;

-- Reviewer: Can review and approve submissions
do $$
begin
  if not exists (select 1 from pg_roles where rolname = 'coastalpulse_reviewer') then
    create role coastalpulse_reviewer;
  end if;
end
$$;

-- Admin: Full access
do $$
begin
  if not exists (select 1 from pg_roles where rolname = 'coastalpulse_admin') then
    create role coastalpulse_admin;
  end if;
end
$$;

-- ============================================================================
-- Schema & Table Permissions
-- ============================================================================

-- Raw schema: restricted access
grant usage on schema raw to coastalpulse_viewer, coastalpulse_editor, coastalpulse_reviewer, coastalpulse_admin;
grant select on all tables in schema raw to coastalpulse_viewer;
grant select, insert on all tables in schema raw to coastalpulse_editor, coastalpulse_reviewer;
grant select, insert, update, delete on all tables in schema raw to coastalpulse_admin;

-- Audit schema: reviewers and admins only
grant usage on schema audit to coastalpulse_reviewer, coastalpulse_admin;
grant select on all tables in schema audit to coastalpulse_reviewer, coastalpulse_admin;
grant select, insert, update on audit.approval_workflow to coastalpulse_reviewer, coastalpulse_admin;

-- Analytics schema: read for all, write for admin
grant usage on schema analytics to coastalpulse_viewer, coastalpulse_editor, coastalpulse_reviewer, coastalpulse_admin;
grant select on all tables in schema analytics to coastalpulse_viewer, coastalpulse_editor, coastalpulse_reviewer, coastalpulse_admin;
grant select, insert, update, delete on all tables in schema analytics to coastalpulse_admin;

-- ============================================================================
-- Row-Level Security (RLS) Policies
-- ============================================================================

-- Enable RLS on raw_catch
alter table raw.raw_catch enable row level security;

-- Policy: Viewers see only approved catch data
create policy raw_catch_viewer_approved_only on raw.raw_catch
  for select using (
    exists (
      select 1 from audit.approval_workflow
      where table_name = 'raw.raw_catch'
        and record_id = raw.raw_catch.id
        and status = 'approved'
    )
  );

-- Policy: Editors see their own draft data + all approved
create policy raw_catch_editor_own_draft on raw.raw_catch
  for select using (
    current_user = (
      select created_by from audit.approval_workflow
      where table_name = 'raw.raw_catch'
        and record_id = raw.raw_catch.id
        and status = 'draft'
    )
    or
    exists (
      select 1 from audit.approval_workflow
      where table_name = 'raw.raw_catch'
        and record_id = raw.raw_catch.id
        and status = 'approved'
    )
  );

-- Policy: Editors can insert data
create policy raw_catch_editor_insert on raw.raw_catch
  for insert with check (true);

-- Policy: Editors can only update own draft data
create policy raw_catch_editor_update_own on raw.raw_catch
  for update using (
    current_user = (
      select created_by from audit.approval_workflow
      where table_name = 'raw.raw_catch'
        and record_id = raw.raw_catch.id
        and status = 'draft'
    )
  );

-- Policy: Reviewers & Admins see all data
create policy raw_catch_admin_all on raw.raw_catch
  for all using (
    current_user = any(array['coastalpulse_reviewer', 'coastalpulse_admin'])
  );

-- Enable RLS on raw_effort
alter table raw.raw_effort enable row level security;

-- Same policies for raw_effort
create policy raw_effort_viewer_approved_only on raw.raw_effort
  for select using (
    exists (
      select 1 from audit.approval_workflow
      where table_name = 'raw.raw_effort'
        and record_id = raw.raw_effort.id
        and status = 'approved'
    )
  );

create policy raw_effort_editor_own_draft on raw.raw_effort
  for select using (
    current_user = (
      select created_by from audit.approval_workflow
      where table_name = 'raw.raw_effort'
        and record_id = raw.raw_effort.id
        and status = 'draft'
    )
    or
    exists (
      select 1 from audit.approval_workflow
      where table_name = 'raw.raw_effort'
        and record_id = raw.raw_effort.id
        and status = 'approved'
    )
  );

create policy raw_effort_editor_insert on raw.raw_effort
  for insert with check (true);

create policy raw_effort_editor_update_own on raw.raw_effort
  for update using (
    current_user = (
      select created_by from audit.approval_workflow
      where table_name = 'raw.raw_effort'
        and record_id = raw.raw_effort.id
        and status = 'draft'
    )
  );

create policy raw_effort_admin_all on raw.raw_effort
  for all using (
    current_user = any(array['coastalpulse_reviewer', 'coastalpulse_admin'])
  );

-- ============================================================================
-- Helper Functions for Approval Workflow
-- ============================================================================

-- Function: Approve a catch record
create or replace function audit.approve_catch_record(
  p_record_id integer,
  p_approved_by varchar,
  p_notes text default null
)
returns void as $$
begin
  update audit.approval_workflow
  set
    status = 'approved',
    approved_by = p_approved_by,
    approved_at = current_timestamp,
    approval_notes = p_notes
  where table_name = 'raw.raw_catch'
    and record_id = p_record_id;
    
  update audit.audit_log
  set
    approval_status = 'approved',
    approved_by = p_approved_by,
    approved_at = current_timestamp
  where table_name = 'raw.raw_catch'
    and record_id = p_record_id;
end;
$$ language plpgsql;

-- Function: Approve an effort record
create or replace function audit.approve_effort_record(
  p_record_id integer,
  p_approved_by varchar,
  p_notes text default null
)
returns void as $$
begin
  update audit.approval_workflow
  set
    status = 'approved',
    approved_by = p_approved_by,
    approved_at = current_timestamp,
    approval_notes = p_notes
  where table_name = 'raw.raw_effort'
    and record_id = p_record_id;
    
  update audit.audit_log
  set
    approval_status = 'approved',
    approved_by = p_approved_by,
    approved_at = current_timestamp
  where table_name = 'raw.raw_effort'
    and record_id = p_record_id;
end;
$$ language plpgsql;

-- Function: Reject a record
create or replace function audit.reject_record(
  p_table_name varchar,
  p_record_id integer,
  p_reviewed_by varchar,
  p_notes text
)
returns void as $$
begin
  update audit.approval_workflow
  set
    status = 'rejected',
    reviewed_by = p_reviewed_by,
    reviewed_at = current_timestamp,
    reviewer_notes = p_notes
  where table_name = p_table_name
    and record_id = p_record_id;
end;
$$ language plpgsql;

-- Function: Get current user's role
create or replace function audit.current_user_role()
returns varchar as $$
declare
  user_role varchar;
begin
  if pg_has_role(current_user, 'coastalpulse_admin', 'member') then
    return 'admin';
  elsif pg_has_role(current_user, 'coastalpulse_reviewer', 'member') then
    return 'reviewer';
  elsif pg_has_role(current_user, 'coastalpulse_editor', 'member') then
    return 'editor';
  elsif pg_has_role(current_user, 'coastalpulse_viewer', 'member') then
    return 'viewer';
  else
    return 'unknown';
  end if;
end;
$$ language plpgsql;

-- ============================================================================
-- Audit Views with Role-Based Filtering
-- ============================================================================

-- View: Dashboard summary of approval status
create or replace view audit.approval_dashboard as
select
  status,
  count(*) as record_count,
  min(created_at) as oldest_record,
  max(created_at) as newest_record
from audit.approval_workflow
group by status;

comment on view audit.approval_dashboard is 'Summary of all records by approval status';

-- ============================================================================
-- Security: Prevent direct edits to approved data
-- ============================================================================

-- Trigger: Prevent updates to approved records
create or replace function audit.prevent_approved_updates()
returns trigger as $$
begin
  if exists (
    select 1 from audit.approval_workflow
    where table_name = tg_table_name
      and record_id = new.id
      and status = 'approved'
  ) then
    raise exception 'Cannot modify approved record. Create a new submission to update.';
  end if;
  return new;
end;
$$ language plpgsql;

drop trigger if exists trg_prevent_approved_catch_update on raw.raw_catch;
create trigger trg_prevent_approved_catch_update
  before update on raw.raw_catch
  for each row execute function audit.prevent_approved_updates();

drop trigger if exists trg_prevent_approved_effort_update on raw.raw_effort;
create trigger trg_prevent_approved_effort_update
  before update on raw.raw_effort
  for each row execute function audit.prevent_approved_updates();

-- ============================================================================
-- Grant execute permissions on helper functions
-- ============================================================================

grant execute on function audit.approve_catch_record to coastalpulse_reviewer, coastalpulse_admin;
grant execute on function audit.approve_effort_record to coastalpulse_reviewer, coastalpulse_admin;
grant execute on function audit.reject_record to coastalpulse_reviewer, coastalpulse_admin;
grant execute on function audit.current_user_role to public;
