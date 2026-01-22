# CoastalPulse Database Schema

## Overview

```
┌─────────────────────────────────────────────────────────────┐
│                    COASTALPULSE DATABASE                    │
│                                                             │
│  ┌────────────────┐  ┌────────────────┐  ┌────────────────┐│
│  │     RAW        │  │     AUDIT      │  │   ANALYTICS    ││
│  │  (Ingestion)   │  │   (Governance) │  │ (Transformation)││
│  └────────────────┘  └────────────────┘  └────────────────┘│
│         │                    │                    │         │
│   ┌─────┴─────┐      ┌──────┴──────┐      ┌──────┴──────┐   │
│   │  raw_*    │      │  audit_log  │      │  stg_*      │   │
│   │  tables   │──────│  audit_*    │      │  mart_*     │   │
│   │           │      │  views      │      │  dim_*      │   │
│   └───────────┘      └─────────────┘      └─────────────┘   │
│         △                    │                    │         │
│         │                    │                    │         │
│    Triggers            RLS Policies         dbt Models      │
│    capture             enforce             transform       │
│    changes             access              compute KPIs    │
│                                                             │
└─────────────────────────────────────────────────────────────┘
         │                                           │
         │                                           │
    KoboToolbox                              Dashboards
    Google Forms                            (Metabase)
     Ingestion                              API (FastAPI)
```

## Schema Layers

### 1. RAW Schema (Ingestion)

**Purpose:** Unvalidated data as it arrives from KoboToolbox/forms

```sql
raw
├── raw_catch
│   ├── id (PK)
│   ├── submission_id (UUID, unique)
│   ├── submission_date (when fishing occurred)
│   ├── village_name
│   ├── fisher_name
│   ├── fisher_id
│   ├── species_name (raw, unvalidated)
│   ├── catch_kg
│   ├── catch_count
│   ├── gear_type
│   ├── notes
│   ├── _airbyte_extracted_at (ingestion metadata)
│   ├── _airbyte_loaded_at
│   ├── created_at (row create time)
│   ├── updated_at (row update time)
│   └── ingestion_source (kobo | forms | manual)
│
│   Indexes:
│   - idx_raw_catch_date (submission_date)
│   - idx_raw_catch_village (village_name)
│   - idx_raw_catch_species (species_name)
│   - idx_raw_catch_fisher (fisher_id)
│
│   RLS Enabled: Yes
│   Triggers: trg_audit_raw_catch
│             → audit.audit_raw_catch_changes()
│
└── raw_effort
    ├── id (PK)
    ├── submission_id (UUID, unique)
    ├── submission_date
    ├── village_name
    ├── num_boats
    ├── num_fishers
    ├── effort_hours
    ├── fishing_method
    ├── location_description
    ├── weather_condition
    ├── notes
    ├── _airbyte_extracted_at
    ├── _airbyte_loaded_at
    ├── created_at
    ├── updated_at
    └── ingestion_source
    
    Indexes: Similar to raw_catch
    RLS Enabled: Yes
    Triggers: trg_audit_raw_effort
              → audit.audit_raw_effort_changes()
```

### 2. AUDIT Schema (Governance & Compliance)

**Purpose:** Track all changes, enforce approval workflow, enable rollback

```sql
audit
├── audit_log (APPEND-ONLY)
│   ├── id (PK, bigserial)
│   ├── table_name (raw.raw_catch | raw.raw_effort)
│   ├── record_id (FK to raw table)
│   ├── submission_id (UUID for tracking)
│   ├── operation (INSERT | UPDATE | DELETE)
│   ├── changed_by (user who made change)
│   ├── changed_at (timestamp of change)
│   ├── old_values (JSONB, previous state)
│   ├── new_values (JSONB, new state)
│   ├── change_summary (human text)
│   ├── approval_status (draft | reviewed | approved)
│   ├── approved_by (user who approved)
│   ├── approved_at (approval timestamp)
│   └── approval_notes (approval context)
│
│   Indexes:
│   - idx_audit_log_table (table_name)
│   - idx_audit_log_record (table_name, record_id)
│   - idx_audit_log_date (changed_at)
│   - idx_audit_log_user (changed_by)
│   - idx_audit_log_status (approval_status)
│   - idx_audit_log_values (new_values GIN)
│
│   Characteristics:
│   - No UPDATE allowed (only INSERTs)
│   - No DELETE allowed (immutable)
│   - Primary source of truth for compliance
│
├── approval_workflow
│   ├── id (PK)
│   ├── table_name (raw.raw_catch | raw.raw_effort)
│   ├── record_id (FK)
│   ├── submission_id (UUID)
│   ├── status (draft | reviewed | approved | rejected)
│   ├── created_by (creator user)
│   ├── created_at (creation timestamp)
│   ├── submitted_by (who submitted for review)
│   ├── submitted_at
│   ├── reviewed_by (reviewer user)
│   ├── reviewed_at
│   ├── reviewer_notes
│   ├── approved_by (approver user)
│   ├── approved_at
│   └── approval_notes
│
│   Constraint:
│   - UNIQUE (table_name, record_id, submission_id)
│
│   Purpose:
│   - Track approval journey of each record
│   - Enable workflow (draft → reviewed → approved)
│   - Supports rejections with feedback
│
├── Views:
│   ├── recent_changes (last 100 audit entries)
│   ├── pending_approvals (draft records awaiting review)
│   ├── record_change_history (all changes for a record)
│   └── approval_dashboard (summary by status)
│
├── Functions:
│   ├── approve_catch_record(record_id, user, notes)
│   ├── approve_effort_record(record_id, user, notes)
│   ├── reject_record(table, record_id, user, notes)
│   ├── prevent_approved_updates() [trigger]
│   ├── current_user_role() [helper]
│   ├── audit_raw_catch_changes() [trigger fn]
│   └── audit_raw_effort_changes() [trigger fn]
│
└── Triggers:
    ├── trg_audit_raw_catch (on raw.raw_catch)
    ├── trg_audit_raw_effort (on raw.raw_effort)
    ├── trg_prevent_approved_catch_update (on raw.raw_catch)
    └── trg_prevent_approved_effort_update (on raw.raw_effort)
```

### 3. ANALYTICS Schema (Transformation & BI)

**Purpose:** Cleaned, standardized data ready for analysis & dashboards

```sql
analytics
├── staging (dbt views)
│   ├── stg_catch
│   │   ├── Cleans raw_catch data
│   │   ├── Validates values (outliers, nulls)
│   │   ├── Fuzzy-matches species names
│   │   └── Flags quality issues
│   │
│   └── stg_effort
│       ├── Cleans raw_effort data
│       ├── Standardizes effort units (fisher-hours)
│       └── Validates boat/fisher counts
│
├── intermediate (dbt views)
│   ├── [Reusable transformations]
│   ├── Example: int_catch_effort_joined
│   └── Example: int_kpis_computed
│
├── marts (dbt tables)
│   │
│   ├── dimensions
│   │   ├── dim_date
│   │   │   ├── date_id
│   │   │   ├── date_day
│   │   │   ├── year, month, quarter, week
│   │   │   ├── day_of_week, day_of_month
│   │   │   ├── is_weekend
│   │   │   └── [time-based reporting columns]
│   │   │
│   │   ├── dim_species
│   │   │   ├── species_id (PK)
│   │   │   ├── species_name (standardized)
│   │   │   ├── scientific_name
│   │   │   ├── category (pelagic, demersal, etc.)
│   │   │   ├── species_group (finfish, invertebrate)
│   │   │   └── is_active
│   │   │
│   │   └── dim_village
│   │       ├── village_id (PK)
│   │       ├── village_name
│   │       ├── latitude, longitude
│   │       ├── geom (PostGIS geometry)
│   │       └── is_active
│   │
│   ├── facts
│   │   ├── fact_catch_effort
│   │   │   ├── submission_date
│   │   │   ├── village_name
│   │   │   ├── catch_id, effort_id
│   │   │   ├── species_name, gear_type
│   │   │   ├── catch_kg, catch_count
│   │   │   ├── num_boats, num_fishers
│   │   │   ├── standardized_effort
│   │   │   ├── fishing_method
│   │   │   └── [joined catch + effort]
│   │   │
│   │   └── fact_kpis_daily
│   │       ├── submission_date
│   │       ├── village_name
│   │       ├── species_name
│   │       ├── total_catch_kg, total_catch_count
│   │       ├── cpue_kg_per_effort
│   │       ├── catch_count_per_effort
│   │       ├── mean_weight_kg
│   │       ├── total_boats, total_fishers
│   │       ├── effort_per_fisher
│   │       └── [daily aggregated metrics]
│   │
│   └── summary
│       ├── mart_cpue_daily
│       │   ├── Enriched with dimension keys
│       │   ├── submission_date
│       │   ├── village_id, species_id
│       │   ├── cpue_kg_per_effort
│       │   ├── anomaly_flag
│       │   └── [for dashboard drill-down]
│       │
│       └── mart_kpis_weekly
│           ├── year_week, year, month, quarter
│           ├── village_id, species_id
│           ├── weekly_catch_kg, weekly_cpue
│           ├── min/avg/max cpue
│           ├── cpue_pct_change_wow
│           ├── days_with_data
│           ├── prev_week_avg_cpue
│           └── [aggregated, ready for dashboards]
│
└── seed_data
    ├── species_lookup (CSV seed)
    │   ├── raw_species_name → standardized_name
    │   └── Maps messy input to canonical
    │
    └── village_master (CSV seed)
        ├── village_id, name, lat/lon
        └── Reference data for joins
```

## Data Flow (End-to-End)

```
1. INGESTION
   KoboToolbox / Google Forms
            │
            ↓
   raw.raw_catch ← Insert + Update + Delete
   raw.raw_effort        │
            │            ├─→ Trigger: audit_raw_catch_changes()
            │            │         │
            │            └─→ audit.audit_log (append)
            │                │
            │                └─→ audit.approval_workflow (status=draft)
            │
            ↓
2. VALIDATION & STAGING (dbt)
   stg_catch
   stg_effort
            │
            ├─ Validate species names (fuzzy match)
            ├─ Standardize effort units
            ├─ Flag outliers
            └─ Remove invalid records
            │
            ↓
3. INTEGRATION (dbt)
   fact_catch_effort (join daily catch + effort)
   fact_kpis_daily (compute CPUE, metrics)
            │
            ├─ CPUE = catch_kg / standardized_effort
            ├─ Effort trends
            ├─ Species diversity
            └─ Anomaly flags
            │
            ↓
4. ENRICHMENT (dbt)
   mart_cpue_daily (join dimensions)
            │
            ├─ dim_date (year, week, etc.)
            ├─ dim_species (scientific names)
            ├─ dim_village (coordinates)
            └─ Ready for drill-down
            │
            ↓
5. AGGREGATION (dbt)
   mart_kpis_weekly
            │
            ├─ Weekly aggregates
            ├─ WoW trends
            ├─ Anomaly thresholds
            └─ Ready for dashboards
            │
            ↓
6. APPROVAL (SQL functions)
   Reviewer calls audit.approve_*_record()
            │
            ├─ Sets approval_workflow.status = 'approved'
            ├─ Sets audit.audit_log.approval_status = 'approved'
            └─ Record now visible to dashboard queries
            │
            ↓
7. DASHBOARDS & APIs
   Dashboard queries
            │
            ├─ SELECT from mart_* WHERE approved
            ├─ RLS enforces visibility (viewer sees approved only)
            └─ FastAPI endpoints serve to frontend
```

## Access Layer (Role-Based)

```sql
Roles:
├── coastalpulse_viewer
│   ├── Can: SELECT raw_catch, raw_effort (approved only via RLS)
│   ├── Can: SELECT analytics.*
│   └── Cannot: INSERT, UPDATE, DELETE
│
├── coastalpulse_editor
│   ├── Can: INSERT raw_catch, raw_effort
│   ├── Can: UPDATE own draft records (via RLS)
│   ├── Can: SELECT own drafts + all approved (via RLS)
│   └── Cannot: See other editors' drafts
│
├── coastalpulse_reviewer
│   ├── Can: SELECT all raw data (RLS bypassed for reviewer role)
│   ├── Can: UPDATE audit.approval_workflow
│   ├── Can: EXECUTE approve_*/reject_record functions
│   └── Cannot: Edit raw data directly
│
└── coastalpulse_admin
    ├── Can: Everything (full access)
    ├── Can: Manage roles, set grants
    └── Cannot: Nothing

RLS Policies:
├── raw_catch_viewer_approved_only
├── raw_catch_editor_own_draft
├── raw_catch_editor_update_own
├── raw_catch_admin_all
├── [Same for raw_effort]
└── Prevent update of approved records (trigger)
```

## Indexes & Performance

```sql
Raw tables:
├── PK on id
├── UNIQUE on submission_id (tracking across systems)
├── submission_date (time-range queries)
├── village_name (location filtering)
├── species_name (species trends)
└── fisher_id (individual accountability)

Audit tables:
├── PK on id
├── (table_name, record_id) — find history of record
├── changed_at — recent changes
├── changed_by — user activity
├── approval_status — pending reviews
└── GIN on new_values — JSON column search

Marts:
├── (submission_date, village_id) — dashboard filters
├── (year_week, species_id) — weekly trends
├── cpue_pct_change_wow — anomaly queries
└── Clustered if very large (future)
```

## Audit Trail Example Flow

```
Friday 2026-01-21, 10:00 AM
├─ Fisher (editor_001) catches 50 kg trevally
│  └─ INSERT into raw.raw_catch
│     ├─ Trigger fires
│     ├─ CREATE audit_log entry (status=draft, operation=INSERT)
│     └─ CREATE approval_workflow row (status=draft, created_by=editor_001)
│
├─ 10:15 AM
│  ├─ Fisher corrects to 52.5 kg (typo)
│  └─ UPDATE raw.raw_catch set catch_kg=52.5
│     ├─ Trigger fires
│     ├─ CREATE audit_log entry (status=draft, operation=UPDATE, old→new)
│     └─ RESET approval_workflow status=draft (for re-review)
│
├─ 11:00 AM
│  ├─ Reviewer (reviewer_001) sees pending in dashboard
│  ├─ Checks audit trail (sees INSERT + UPDATE + notes)
│  └─ Calls SELECT audit.approve_catch_record(5, 'reviewer_001', 'Field verified')
│     ├─ UPDATE approval_workflow set status=approved, approved_by=reviewer_001
│     └─ UPDATE audit_log set approval_status=approved
│
└─ 2:00 PM
   ├─ Dashboard query runs
   ├─ SELECT from raw_catch WHERE approved
   ├─ Sees 52.5 kg trevally (latest approved state)
   └─ Managers see in CPUE chart
```

## Key Design Decisions

1. **Append-only audit_log**: No deletions, immutable record for compliance
2. **JSONB old/new values**: Full state capture for rollback capability
3. **Row-Level Security (RLS)**: Fine-grained access without application logic
4. **Approval workflow table**: Separate from audit_log for workflow state
5. **Triggers on raw tables**: Automatic capture, no manual logging needed
6. **PostGIS support**: Ready for spatial analysis (nearest villages, etc.)
7. **Seed data as CSV**: Easy to version-control, load with dbt

## Next Steps

- [Set up Airflow DAGs](../airflow/README.md) to orchestrate dbt runs
- [Configure FastAPI](../api/README.md) to serve approved data
- [Build Metabase dashboards](../dashboards/README.md) against marts schema
- [Implement data quality tests](../dbt/tests/README.md) in dbt
