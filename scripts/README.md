# CoastalPulse Database Setup & Configuration

Environment variables used by setup scripts:

## Connection
- `DB_HOST` — PostgreSQL host (default: localhost)
- `DB_PORT` — PostgreSQL port (default: 5432)
- `DB_USER` — PostgreSQL user (default: postgres)
- `DB_PASSWORD` — PostgreSQL password (required)
- `DB_NAME` — Database name to create (default: coastalpulse)

## Example .env

```bash
DB_HOST=localhost
DB_PORT=5432
DB_USER=postgres
DB_PASSWORD=your_secure_password
DB_NAME=coastalpulse
```

## Quick Start (Local Development)

### 1. Install PostgreSQL

```bash
# macOS with Homebrew
brew install postgresql@15

# Or download from https://www.postgresql.org/download/
```

### 2. Install Python dependencies

```bash
pip install psycopg2-binary
```

### 3. Start PostgreSQL (if using Homebrew)

```bash
brew services start postgresql@15
# or
pg_ctl -D /usr/local/var/postgresql@15 start
```

### 4. Run setup script

```bash
# Interactive (will prompt for password)
python scripts/setup_db.py

# With arguments
python scripts/setup_db.py --host localhost --user postgres --password mypass

# From .env file
cp .env.example .env  # edit with your credentials
python scripts/setup_db.py --env .env
```

### 5. Verify setup

```bash
psql -h localhost -U postgres -d coastalpulse
```

Inside psql:

```sql
-- Check schemas
\dn

-- Check tables
\dt raw.*

-- Check audit tables
\dt audit.*

-- Check roles
\du

-- Check sample data
select count(*) from raw.raw_catch;
select count(*) from raw.raw_effort;
```

## Database Structure

```
coastalpulse (main database)
├── raw (schema)
│   ├── raw_catch (table) — daily catch submissions
│   └── raw_effort (table) — daily fishing effort
├── audit (schema)
│   ├── audit_log (table) — immutable change log
│   ├── approval_workflow (table) — approval status tracking
│   ├── audit_raw_catch_changes() — trigger function
│   └── audit_raw_effort_changes() — trigger function
├── analytics (schema)
│   ├── staging (schema) — dbt staging models
│   ├── intermediate (schema) — dbt intermediate models
│   ├── marts (schema) — dbt output tables/views
│   └── seed_data (schema) — reference data
└── public (default schema)
```

## Roles & Access Control

```
coastalpulse_viewer   → read dashboards (approved data only)
coastalpulse_editor   → submit & edit draft data
coastalpulse_reviewer → approve submissions
coastalpulse_admin    → full access, manage settings
```

Row-Level Security (RLS) policies enforce access based on role and approval status.

## Setup Scripts (SQL)

| File | Purpose |
|------|---------|
| `01_raw_schema.sql` | Raw tables (catch, effort) |
| `02_audit_schema.sql` | Audit trail (triggers, audit_log) |
| `03_rbac.sql` | Role-based access control + RLS |
| `04_sample_data.sql` | Test data for development |

## Common Tasks

### Create application users

```bash
# As postgres user
createuser -P coastalpulse_viewer    # will prompt for password
createuser -P coastalpulse_editor
createuser -P coastalpulse_reviewer
createuser -P coastalpulse_admin

# Grant roles
psql -d coastalpulse -c "GRANT coastalpulse_admin TO coastalpulse_admin;"
psql -d coastalpulse -c "GRANT coastalpulse_reviewer TO coastalpulse_reviewer;"
# etc.
```

### View approval status

```sql
-- From within psql:
select * from audit.approval_dashboard;

-- Pending approvals
select * from audit.pending_approvals;

-- Recent changes
select * from audit.recent_changes;
```

### Approve a record

```sql
-- Approve catch record ID 5
select audit.approve_catch_record(5, 'reviewer_user', 'Looks good');

-- Check it's approved
select * from audit.approval_workflow where record_id = 5;
```

### Query audit log

```sql
-- Recent changes
select * from audit.audit_log order by changed_at desc limit 20;

-- Changes by specific user
select * from audit.audit_log where changed_by = 'fisher_001' order by changed_at desc;

-- Changes to a specific record
select * from audit.audit_log where record_id = 5 and table_name = 'raw.raw_catch';

-- Changes to catch data on specific date
select * from audit.audit_log 
where table_name = 'raw.raw_catch' 
  and changed_at::date = '2026-01-20'
order by changed_at;
```

## Troubleshooting

### Connection refused
- Ensure PostgreSQL is running: `pg_isready -h localhost`
- Check port is correct (default 5432)
- Check firewall/network settings

### Role already exists
- Scripts are idempotent; re-run setup script safely
- Or drop & recreate: `drop role if exists coastalpulse_viewer;`

### Permission denied errors
- Ensure `coastalpulse_admin` role has proper grants
- Check RLS policies: `select * from pg_policies where schemaname = 'raw';`

### Sample data not loading
- Check audit triggers are enabled
- Ensure `raw.raw_catch` and `raw.raw_effort` tables exist

## Next Steps

1. **Configure dbt:** `cd dbt && dbt debug`
2. **Run transformations:** `dbt run`
3. **Run tests:** `dbt test`
4. **Set up Airflow:** See `airflow/` README
5. **Build dashboards:** Connect Metabase/Power BI to `analytics.marts` schema
