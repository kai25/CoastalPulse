-- ============================================================================
-- CoastalPulse Audit Trail & Change Tracking
-- ============================================================================
-- Implements row-level audit logging for data governance
-- Features:
--   - Track all changes (who, what, when, old value → new value)
--   - Approval workflow (draft → reviewed → approved)
--   - Full rollback capability
--   - Compliance & accountability
-- ============================================================================

create schema if not exists audit;

-- ============================================================================
-- Audit Log Table
-- ============================================================================
-- Stores every change to raw_catch and raw_effort tables
-- Populated by PostgreSQL triggers

create table if not exists audit.audit_log (
  id bigserial primary key,
  table_name varchar(255) not null,  -- 'raw.raw_catch' or 'raw.raw_effort'
  record_id integer not null,
  submission_id uuid not null,
  operation varchar(10) not null,  -- INSERT, UPDATE, DELETE
  changed_by varchar(255) not null,  -- user who made change
  changed_at timestamp with time zone not null default current_timestamp,
  old_values jsonb,  -- previous row (NULL for INSERT)
  new_values jsonb,  -- new row (NULL for DELETE)
  change_summary text,  -- human-readable summary
  approval_status varchar(50) default 'draft',  -- draft, reviewed, approved
  approved_by varchar(255),
  approved_at timestamp with time zone,
  approval_notes text
);

create index idx_audit_log_table on audit.audit_log(table_name);
create index idx_audit_log_record on audit.audit_log(table_name, record_id);
create index idx_audit_log_date on audit.audit_log(changed_at);
create index idx_audit_log_user on audit.audit_log(changed_by);
create index idx_audit_log_status on audit.audit_log(approval_status);
create index idx_audit_log_values on audit.audit_log using gin(new_values);

comment on table audit.audit_log is 'Complete audit trail of all changes to catch and effort data. Immutable record for compliance and rollback.';
comment on column audit.audit_log.changed_by is 'User ID/email who made the change';
comment on column audit.audit_log.old_values is 'JSON of previous row state (for rollback)';
comment on column audit.audit_log.new_values is 'JSON of new row state';
comment on column audit.audit_log.approval_status is 'Whether this change has been reviewed/approved for official use';

-- ============================================================================
-- Approval Status Table
-- ============================================================================
-- Tracks approval workflow for catch/effort records
-- Used to implement "official" vs "draft" data for dashboard consumption

create table if not exists audit.approval_workflow (
  id serial primary key,
  table_name varchar(255) not null,
  record_id integer not null,
  submission_id uuid not null,
  status varchar(50) not null default 'draft',  -- draft, reviewed, approved, rejected
  created_by varchar(255) not null,
  created_at timestamp with time zone default current_timestamp,
  submitted_by varchar(255),
  submitted_at timestamp with time zone,
  reviewed_by varchar(255),
  reviewed_at timestamp with time zone,
  reviewer_notes text,
  approved_by varchar(255),
  approved_at timestamp with time zone,
  approval_notes text,
  unique(table_name, record_id, submission_id)
);

create index idx_approval_status on audit.approval_workflow(status);
create index idx_approval_record on audit.approval_workflow(table_name, record_id);

comment on table audit.approval_workflow is 'Approval workflow for catch/effort records. Controls which data is "official" for dashboards.';

-- ============================================================================
-- Audit Trigger Functions
-- ============================================================================

-- Function: Trigger for auditing raw_catch changes
create or replace function audit.audit_raw_catch_changes()
returns trigger as $$
declare
  change_summary text;
  affected_columns text[];
begin
  if tg_op = 'INSERT' then
    change_summary := format(
      'New catch submission: %s kg of %s from %s on %s',
      new.catch_kg,
      new.species_name,
      new.village_name,
      new.submission_date
    );
    
    insert into audit.audit_log (
      table_name, record_id, submission_id, operation,
      changed_by, changed_at, old_values, new_values,
      change_summary, approval_status
    ) values (
      'raw.raw_catch', new.id, new.submission_id, 'INSERT',
      coalesce(current_user, 'system'), current_timestamp,
      null,
      row_to_json(new),
      change_summary,
      'draft'  -- new submissions start as draft
    );
    
    -- Create initial approval workflow record
    insert into audit.approval_workflow (
      table_name, record_id, submission_id, status,
      created_by, created_at
    ) values (
      'raw.raw_catch', new.id, new.submission_id, 'draft',
      coalesce(current_user, 'system'), current_timestamp
    ) on conflict do nothing;
    
    return new;

  elsif tg_op = 'UPDATE' then
    -- Build list of changed columns
    if old.catch_kg != new.catch_kg then
      affected_columns := array_append(affected_columns, format('catch: %s → %s kg', old.catch_kg, new.catch_kg));
    end if;
    if old.species_name != new.species_name then
      affected_columns := array_append(affected_columns, format('species: %s → %s', old.species_name, new.species_name));
    end if;
    if old.fisher_name != new.fisher_name then
      affected_columns := array_append(affected_columns, format('fisher: %s → %s', old.fisher_name, new.fisher_name));
    end if;
    if old.notes != new.notes then
      affected_columns := array_append(affected_columns, 'notes updated');
    end if;
    
    change_summary := array_to_string(affected_columns, '; ');
    
    insert into audit.audit_log (
      table_name, record_id, submission_id, operation,
      changed_by, changed_at, old_values, new_values,
      change_summary, approval_status
    ) values (
      'raw.raw_catch', new.id, new.submission_id, 'UPDATE',
      coalesce(current_user, 'system'), current_timestamp,
      row_to_json(old),
      row_to_json(new),
      change_summary,
      'draft'  -- edits reset to draft for re-review
    );
    
    return new;

  elsif tg_op = 'DELETE' then
    change_summary := format(
      'Deleted catch submission: %s kg of %s from %s',
      old.catch_kg,
      old.species_name,
      old.village_name
    );
    
    insert into audit.audit_log (
      table_name, record_id, submission_id, operation,
      changed_by, changed_at, old_values, new_values,
      change_summary, approval_status
    ) values (
      'raw.raw_catch', old.id, old.submission_id, 'DELETE',
      coalesce(current_user, 'system'), current_timestamp,
      row_to_json(old),
      null,
      change_summary,
      'draft'
    );
    
    return old;
  end if;
end;
$$ language plpgsql;

-- Function: Trigger for auditing raw_effort changes
create or replace function audit.audit_raw_effort_changes()
returns trigger as $$
declare
  change_summary text;
  affected_columns text[];
begin
  if tg_op = 'INSERT' then
    change_summary := format(
      'New effort submission: %s fishers, %s hours in %s on %s',
      new.num_fishers,
      new.effort_hours,
      new.village_name,
      new.submission_date
    );
    
    insert into audit.audit_log (
      table_name, record_id, submission_id, operation,
      changed_by, changed_at, old_values, new_values,
      change_summary, approval_status
    ) values (
      'raw.raw_effort', new.id, new.submission_id, 'INSERT',
      coalesce(current_user, 'system'), current_timestamp,
      null,
      row_to_json(new),
      change_summary,
      'draft'
    );
    
    insert into audit.approval_workflow (
      table_name, record_id, submission_id, status,
      created_by, created_at
    ) values (
      'raw.raw_effort', new.id, new.submission_id, 'draft',
      coalesce(current_user, 'system'), current_timestamp
    ) on conflict do nothing;
    
    return new;

  elsif tg_op = 'UPDATE' then
    if old.num_fishers != new.num_fishers then
      affected_columns := array_append(affected_columns, format('fishers: %s → %s', old.num_fishers, new.num_fishers));
    end if;
    if old.effort_hours != new.effort_hours then
      affected_columns := array_append(affected_columns, format('hours: %s → %s', old.effort_hours, new.effort_hours));
    end if;
    if old.fishing_method != new.fishing_method then
      affected_columns := array_append(affected_columns, format('method: %s → %s', old.fishing_method, new.fishing_method));
    end if;
    
    change_summary := array_to_string(affected_columns, '; ');
    
    insert into audit.audit_log (
      table_name, record_id, submission_id, operation,
      changed_by, changed_at, old_values, new_values,
      change_summary, approval_status
    ) values (
      'raw.raw_effort', new.id, new.submission_id, 'UPDATE',
      coalesce(current_user, 'system'), current_timestamp,
      row_to_json(old),
      row_to_json(new),
      change_summary,
      'draft'
    );
    
    return new;

  elsif tg_op = 'DELETE' then
    change_summary := format(
      'Deleted effort submission: %s fishers, %s hours in %s',
      old.num_fishers,
      old.effort_hours,
      old.village_name
    );
    
    insert into audit.audit_log (
      table_name, record_id, submission_id, operation,
      changed_by, changed_at, old_values, new_values,
      change_summary, approval_status
    ) values (
      'raw.raw_effort', old.id, old.submission_id, 'DELETE',
      coalesce(current_user, 'system'), current_timestamp,
      row_to_json(old),
      null,
      change_summary,
      'draft'
    );
    
    return old;
  end if;
end;
$$ language plpgsql;

-- ============================================================================
-- Install Triggers
-- ============================================================================

drop trigger if exists trg_audit_raw_catch on raw.raw_catch;
create trigger trg_audit_raw_catch
  after insert or update or delete on raw.raw_catch
  for each row execute function audit.audit_raw_catch_changes();

drop trigger if exists trg_audit_raw_effort on raw.raw_effort;
create trigger trg_audit_raw_effort
  after insert or update or delete on raw.raw_effort
  for each row execute function audit.audit_raw_effort_changes();

-- ============================================================================
-- Audit Helper Views
-- ============================================================================

-- View: Recent audit entries (last 100 changes)
create or replace view audit.recent_changes as
select
  id,
  table_name,
  record_id,
  operation,
  changed_by,
  changed_at,
  change_summary,
  approval_status,
  approved_by,
  approved_at
from audit.audit_log
order by changed_at desc
limit 100;

comment on view audit.recent_changes is 'Last 100 audit log entries for monitoring';

-- View: Pending approvals (draft records waiting for review)
create or replace view audit.pending_approvals as
select
  aw.id,
  aw.table_name,
  aw.record_id,
  aw.submission_id,
  aw.status,
  aw.created_by,
  aw.created_at,
  count(distinct al.id) as change_count
from audit.approval_workflow aw
left join audit.audit_log al
  on aw.table_name = al.table_name
  and aw.record_id = al.record_id
where aw.status = 'draft'
group by aw.id, aw.table_name, aw.record_id, aw.submission_id, aw.status, aw.created_by, aw.created_at
order by aw.created_at asc;

comment on view audit.pending_approvals is 'All draft records awaiting review/approval';

-- View: Change history for a specific record
create or replace view audit.record_change_history as
select
  al.id,
  al.table_name,
  al.record_id,
  al.operation,
  al.changed_by,
  al.changed_at,
  al.old_values,
  al.new_values,
  al.change_summary
from audit.audit_log al
order by al.changed_at desc;

comment on view audit.record_change_history is 'Full change history for any record (filter by table_name + record_id)';
