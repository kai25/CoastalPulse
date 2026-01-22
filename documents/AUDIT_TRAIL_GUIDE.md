# PostgreSQL Audit Trail & RBAC Implementation Guide

## Overview

This document explains the data governance architecture implemented in CoastalPulse:
- **Audit Trail:** Complete change tracking for compliance & rollback
- **RBAC:** Role-based access control with Row-Level Security (RLS)
- **Approval Workflow:** Draft → Reviewed → Approved data states

## Architecture

### Data States

All catch & effort records flow through an approval workflow:

```
INSERT by editor
    ↓
[DRAFT] — only creator can see/edit
    ↓
[REVIEWED] — reviewer has examined, can reject or approve
    ↓
[APPROVED] — "official" data, used by dashboards, viewers can see
```

Dashboards only query `approved` records, ensuring data quality before consumption.

### Audit Log Immutability

Every change (INSERT, UPDATE, DELETE) is automatically logged in `audit.audit_log`:
- What changed: old_values → new_values (JSON)
- Who: `changed_by` user
- When: `changed_at` timestamp
- Why: `change_summary` human text
- Status: `approval_status` (draft, reviewed, approved)

Audit log is **append-only** — no deletions allowed (enforced by constraints).

## Key Tables

### 1. Raw Data Tables

```sql
-- raw.raw_catch
id, submission_id (uuid), submission_date, village_name, 
species_name, catch_kg, catch_count, gear_type, notes, 
created_at, updated_at, ingestion_source

-- raw.raw_effort
id, submission_id (uuid), submission_date, village_name,
num_boats, num_fishers, effort_hours, fishing_method,
location_description, weather_condition, notes,
created_at, updated_at, ingestion_source
```

Both tables have RLS policies enabled.

### 2. Audit Tables

```sql
-- audit.audit_log (append-only)
id, table_name, record_id, submission_id (uuid),
operation (INSERT|UPDATE|DELETE),
changed_by, changed_at,
old_values (jsonb), new_values (jsonb),
change_summary, approval_status,
approved_by, approved_at, approval_notes

-- audit.approval_workflow
id, table_name, record_id, submission_id,
status (draft|reviewed|approved|rejected),
created_by, created_at,
reviewed_by, reviewed_at, reviewer_notes,
approved_by, approved_at, approval_notes
```

## How It Works

### Example: Editor Submits Catch Data

1. **Editor inserts record:**
   ```sql
   insert into raw.raw_catch (
     submission_date, village_name, species_name, catch_kg
   ) values ('2026-01-21', 'Village A', 'trevally', 50.0);
   ```

2. **Trigger fires automatically:**
   - Captures old/new values as JSON
   - Inserts into `audit.audit_log` with status='draft'
   - Creates row in `approval_workflow` with status='draft', created_by='editor_user'

3. **Audit log entry created:**
   ```
   id: 1001
   table_name: 'raw.raw_catch'
   record_id: 5
   operation: 'INSERT'
   changed_by: 'editor_user'
   old_values: null
   new_values: {
     "id": 5,
     "submission_date": "2026-01-21",
     "village_name": "Village A",
     "species_name": "trevally",
     "catch_kg": 50.0
   }
   change_summary: 'New catch submission: 50.0 kg of trevally from Village A on 2026-01-21'
   approval_status: 'draft'
   ```

4. **Reviewer sees in dashboard:**
   ```sql
   select * from audit.pending_approvals;
   -- Shows draft record pending review
   ```

5. **Reviewer approves:**
   ```sql
   select audit.approve_catch_record(5, 'reviewer_user', 'Data verified in field');
   ```
   - Updates `approval_workflow` status='approved'
   - Updates `audit.audit_log` approval_status='approved'

6. **Dashboard queries approved data:**
   ```sql
   select * from raw.raw_catch
   where exists (
     select 1 from audit.approval_workflow
     where table_name='raw.raw_catch' and record_id=id and status='approved'
   );
   ```

### Example: Editor Edits Record

1. **Editor updates their own draft:**
   ```sql
   update raw.raw_catch
   set catch_kg = 52.5
   where id = 5 and /* RLS ensures they own this draft */;
   ```

2. **Trigger fires:**
   - Captures old (50.0) → new (52.5)
   - Inserts new entry in `audit.audit_log`
   - Resets `approval_workflow` status back to 'draft' for re-review

3. **Audit log shows edit history:**
   ```sql
   select changed_at, operation, old_values->>'catch_kg' as old, 
          new_values->>'catch_kg' as new, changed_by
   from audit.audit_log
   where record_id = 5 and table_name = 'raw.raw_catch'
   order by changed_at;
   
   -- Output:
   -- 2026-01-21 10:00:00 | INSERT | null | 50.0 | editor_user
   -- 2026-01-21 10:15:00 | UPDATE | 50.0 | 52.5 | editor_user
   ```

## Row-Level Security (RLS) Policies

### Policy: Viewers see only approved data

```sql
create policy raw_catch_viewer_approved_only on raw.raw_catch
  for select using (
    exists (
      select 1 from audit.approval_workflow
      where table_name = 'raw.raw_catch'
        and record_id = raw.raw_catch.id
        and status = 'approved'
    )
  );
```

**Effect:** When viewer queries `select * from raw.raw_catch`, only approved rows are returned.

### Policy: Editors see their own drafts + all approved

```sql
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
```

**Effect:** Editors see their own draft data + all approved data, but NOT other editors' drafts.

### Policy: Editors can only update their own drafts

```sql
create policy raw_catch_editor_update_own on raw.raw_catch
  for update using (
    current_user = (
      select created_by from audit.approval_workflow
      where table_name = 'raw.raw_catch'
        and record_id = raw.raw_catch.id
        and status = 'draft'
    )
  );
```

**Effect:** Prevents "silent overwrites" — each user can only edit their own submissions.

### Policy: Approved records are immutable

```sql
create trigger trg_prevent_approved_catch_update
  before update on raw.raw_catch
  for each row execute function audit.prevent_approved_updates();
```

**Effect:** Attempts to update approved records raise exception, forcing new submission instead.

## Roles & Permissions

### Viewer
- **Can:** `SELECT` from analytics (approved data only via RLS)
- **Cannot:** INSERT, UPDATE, DELETE
- **Use case:** Managers viewing dashboards

### Editor
- **Can:** `INSERT` new records, `UPDATE` own drafts (via RLS)
- **Cannot:** See other editors' drafts, modify approved data
- **Use case:** Fishers, data collectors

### Reviewer
- **Can:** `SELECT` all data (bypasses RLS), UPDATE approval_workflow, call approval functions
- **Cannot:** Edit raw data directly, manage roles
- **Use case:** Data quality officers, senior managers

### Admin
- **Can:** Everything (full access, RLS bypass)
- **Cannot:** Nothing
- **Use case:** System administrator

## Practical SQL Examples

### 1. Approve multiple catch records from today

```sql
select audit.approve_catch_record(id, 'reviewer_001', 'Batch approved')
from audit.approval_workflow
where table_name = 'raw.raw_catch'
  and status = 'draft'
  and date(created_at) = current_date;
```

### 2. Find records with high changes (data quality check)

```sql
with change_counts as (
  select record_id, count(*) as num_changes
  from audit.audit_log
  where table_name = 'raw.raw_catch'
  group by record_id
  having count(*) > 3  -- edited more than 3 times
)
select aw.*, cc.num_changes
from audit.approval_workflow aw
join change_counts cc on aw.record_id = cc.record_id
where aw.table_name = 'raw.raw_catch'
  and aw.status = 'approved';
```

### 3. Revert a record (rollback)

```sql
-- Get old values from audit log
select old_values from audit.audit_log
where table_name = 'raw.raw_catch'
  and record_id = 42
  and operation = 'UPDATE'
order by changed_at desc limit 1;

-- Manually restore (as admin):
update raw.raw_catch
set (catch_kg, species_name) = ('50.0', 'trevally')
where id = 42;
```

### 4. Compliance report: Who changed what

```sql
select
  changed_at::date as change_date,
  changed_by as editor,
  operation,
  change_summary,
  approved_by as approved_by_user,
  approved_at::date as approval_date
from audit.audit_log
where table_name = 'raw.raw_catch'
  and changed_at >= current_date - interval '30 days'
order by changed_at desc;
```

### 5. Audit trail for specific fisher

```sql
select
  aw.created_at,
  aw.status,
  al.operation,
  al.old_values,
  al.new_values,
  al.approved_by
from audit.approval_workflow aw
join audit.audit_log al on aw.record_id = al.record_id
where aw.table_name = 'raw.raw_catch'
  and (al.old_values->>'fisher_id' = 'fisher_001'
       or al.new_values->>'fisher_id' = 'fisher_001')
order by aw.created_at;
```

### 6. Dashboard query (approved data only)

```sql
-- This is what dashboards should run
select
  submission_date,
  village_name,
  species_name,
  sum(catch_kg) as total_kg,
  count(*) as records
from raw.raw_catch rc
where exists (
  select 1 from audit.approval_workflow
  where table_name = 'raw.raw_catch'
    and record_id = rc.id
    and status = 'approved'
)
group by submission_date, village_name, species_name
order by submission_date desc;
```

## Testing Roles & Access

### Connect as different users

```bash
# As viewer (read-only)
psql -h localhost -U coastalpulse_viewer -d coastalpulse

# As editor (submit/edit)
psql -h localhost -U coastalpulse_editor -d coastalpulse

# As reviewer (approve)
psql -h localhost -U coastalpulse_reviewer -d coastalpulse

# As admin (full access)
psql -h localhost -U coastalpulse_admin -d coastalpulse
```

### Test RLS policies

```sql
-- As viewer:
select count(*) from raw.raw_catch;
-- Should be 0 or less (only approved)

-- As editor:
insert into raw.raw_catch (submission_date, village_name, species_name, catch_kg)
values ('2026-01-21', 'Village A', 'trevally', 50.0);
-- Should succeed, creates draft

-- Try to update someone else's draft:
update raw.raw_catch set catch_kg = 55.0 where id = 5;
-- Should fail with RLS error (unless you're the creator)

-- As reviewer:
select count(*) from raw.raw_catch;
-- Should see all records (RLS bypassed for reviewer role)
```

## Monitoring

### Approval dashboard

```sql
select * from audit.approval_dashboard;

-- Output:
-- status    | record_count | oldest_record | newest_record
-- draft     | 12           | 2026-01-15    | 2026-01-21
-- reviewed  | 3            | 2026-01-18    | 2026-01-20
-- approved  | 156          | 2025-12-25    | 2026-01-21
```

### Pending work queue

```sql
select * from audit.pending_approvals
order by created_at asc;

-- Helps reviewer prioritize oldest entries
```

### Audit log search

```sql
-- Search by date range
select * from audit.audit_log
where changed_at between '2026-01-15' and '2026-01-21'
  and table_name = 'raw.raw_catch'
order by changed_at desc;

-- Search by user
select * from audit.audit_log
where changed_by = 'fisher_001'
order by changed_at desc;

-- Search by field change
select * from audit.audit_log
where table_name = 'raw.raw_catch'
  and (old_values->>'species_name' != new_values->>'species_name')
order by changed_at desc;
```

## Best Practices

1. **Always query approved data for dashboards:**
   - Use `audit.approval_workflow` filter in WHERE clause
   - Never show unapproved data to stakeholders

2. **Log who approves what:**
   - Always include user in `approved_by` field
   - Add context in `approval_notes`

3. **Monitor audit log size:**
   - Archive old entries if needed (e.g., move to separate table after 1 year)
   - Create indexes on commonly queried fields

4. **Test role access regularly:**
   - Ensure RLS policies are working as expected
   - Verify editors can't see each other's drafts

5. **Handle failures gracefully:**
   - If an edit fails due to RLS, guide user to request reviewer approval
   - Don't expose detailed RLS error messages to end users

6. **Use approval workflow for accountability:**
   - Reviewers sign off with name, not generic "approved"
   - Keeps human responsibility clear
