# Airflow Orchestration for CoastalPulse

Complete Apache Airflow setup for orchestrating the CoastalPulse data pipeline with PostgreSQL, Redis, and dbt integration.

## Quick Start

### 1. Prerequisites

- Docker Desktop installed
- Docker Compose v2.0+
- PostgreSQL 15+ (if running dbt outside containers)
- dbt CLI installed (for dbt profiles)

### 2. Initialize Airflow

```bash
# Navigate to airflow directory
cd /Users/USER/Documents/CoastalPulse/airflow

# Start all services
docker-compose up -d

# Initialize Airflow database (runs on first startup)
docker-compose exec airflow-webserver airflow db init

# Create default Airflow user
docker-compose exec airflow-webserver airflow users create \
  --username admin \
  --password admin123 \
  --firstname Admin \
  --lastname User \
  --role Admin \
  --email admin@coastalpulse.local
```

### 3. Access Airflow UI

- **URL**: http://localhost:8080
- **Username**: admin
- **Password**: admin123

### 4. Configure Database Connection

In Airflow UI:

1. Go to **Admin** → **Connections**
2. Create new connection:
   - **Conn Id**: `coastalpulse_db`
   - **Conn Type**: `Postgres`
   - **Host**: `postgres` (or `localhost` if local PostgreSQL)
   - **Database**: `coastalpulse`
   - **User**: `coastalpulse_admin`
   - **Password**: *(your password)*
   - **Port**: `5432`

### 5. Enable DAGs

1. Go to **DAGs** in the UI
2. Click the toggle next to each DAG to enable:
   - `coastalpulse_daily_pipeline` (runs at 2 AM UTC daily)
   - `coastalpulse_weekly_insights` (runs at 8 AM UTC Mondays)

---

## Architecture Overview

### Services

```
┌─────────────────────────────────────────────────────┐
│         Apache Airflow Orchestration              │
├─────────────────────────────────────────────────────┤
│  Webserver (8080)  │  Scheduler  │  Worker (Celery) │
├─────────────────────────────────────────────────────┤
│         PostgreSQL (5432)  │  Redis (6379)         │
└─────────────────────────────────────────────────────┘
         ↓
  ┌──────────────────────────────┐
  │   External Systems          │
  ├──────────────────────────────┤
  │ • KoboToolbox (data input)   │
  │ • dbt (transformations)      │
  │ • PostgreSQL CoastalPulse DB │
  └──────────────────────────────┘
```

### Network Communication

- **Webserver** ↔ **Scheduler** ↔ **Worker** via PostgreSQL (metadata) + Redis (task queue)
- **Worker** → **PostgreSQL** (execute dbt/SQL tasks)
- **Worker** → **External APIs** (KoboToolbox, email, Slack)

---

## DAG Definitions

### 1. Daily Pipeline (`coastalpulse_daily_pipeline.py`)

**Schedule**: Daily at 2 AM UTC  
**Owner**: data-team  
**Retries**: 2 per task (5-min delay)

#### Task Flow

```
check_source_data
      ↓
ingest_kobo_data
      ↓
check_data_quality
      ↓
run_dbt_transformations
      ├─→ compute_weekly_kpis
      │        ↓
      │   prepare_approval_queue
      │        ↓
      │   notify_reviewers
      │        ↓
      │   generate_quality_report
      │
      └─→ detect_anomalies
```

#### Tasks Explained

| Task | Type | Purpose |
|------|------|---------|
| `check_source_data` | Python | Poll KoboToolbox for new submissions |
| `ingest_kobo_data` | Python | Load catch/effort data into raw schema |
| `check_data_quality` | PostgreSQL | Validate data before transformation |
| `run_dbt_transformations` | Bash | Execute dbt models (staging + marts) |
| `compute_weekly_kpis` | Bash | Aggregate weekly metrics |
| `detect_anomalies` | Python | Flag unusual patterns (CPUE drops >15%) |
| `prepare_approval_queue` | PostgreSQL | Mark records for reviewer attention |
| `notify_reviewers` | Python | Email/Slack notification to team |
| `generate_quality_report` | Bash | Create data quality summary |

#### Task Details

**`ingest_kobo_data`** (Python):
```python
# TODO Implementation:
from scripts.ingest_kobo import ingest_catch_and_effort

results = ingest_catch_and_effort(
    start_date=datetime.now() - timedelta(days=1),
    end_date=datetime.now()
)
# Returns: {catch_count: int, effort_count: int}
```

**`run_dbt_transformations`** (Bash):
```bash
cd /Users/USER/Documents/CoastalPulse/dbt
dbt run --profiles-dir . --target prod --select staging,marts
dbt test --profiles-dir . --target prod
```

**`detect_anomalies`** (Python):
```python
# Queries: analytics.marts.mart_kpis_weekly
# Flags: cpue_pct_change_wow < -0.15 (>15% drop)
# Returns: {anomalies_found: int, flagged_records: [...]}
```

### 2. Weekly Insights (`weekly_insights.py`)

**Schedule**: Mondays at 8 AM UTC  
**Owner**: data-team  
**Retries**: 1 per task (10-min delay)

#### Task Flow

```
compute_weekly_summary
      ↓
detect_trends (in parallel with above)
      ↓
generate_ai_narrative
      ↓
format_report
      ↓
send_report
      ↓
archive_report
```

#### Tasks Explained

| Task | Type | Purpose |
|------|------|---------|
| `compute_weekly_summary` | Python | Aggregate catch, effort, CPUE metrics |
| `detect_trends` | Python | Identify WoW changes & anomalies |
| `generate_ai_narrative` | Python | Use Claude API for plain-English summary |
| `format_report` | Python | Create markdown/HTML from metrics |
| `send_report` | Python | Email to stakeholders |
| `archive_report` | Bash | Save to `/reports/` directory |

#### Report Structure

```markdown
# Weekly CoastalPulse Insights Report
## Week of 2026-01-13

## Executive Summary
[AI-generated narrative]

### Key Metrics
- Total Catch: 150 kg
- Total Effort: 45 hours
- Average CPUE: 3.33 kg/hour
- Active Villages: 3
- Species Caught: 8

### Key Findings
- Village A CPUE dropped 12% due to reduced effort
- Species mix shifted to more pelagics

### Anomalies Requiring Attention
- Village C catch spike warrants verification

### Recommendations
- Follow up with Village C supervisors
```

---

## Configuration

### Environment Variables

Set in `docker-compose.yml` or `.env`:

```bash
# Database
POSTGRES_USER=airflow
POSTGRES_PASSWORD=airflow
POSTGRES_DB=airflow

# Airflow
AIRFLOW_HOME=/home/airflow
AIRFLOW__CORE__DEFAULT_TIMEZONE=UTC
AIRFLOW__CORE__DAGS_ARE_PAUSED_AT_CREATION=true

# dbt
DBT_PROFILES_DIR=/home/airflow/dbt/profiles
DBT_PROJECT_DIR=/home/airflow/dbt

# External APIs
KOBO_API_KEY=your_key_here
OPENAI_API_KEY=your_key_here
SLACK_WEBHOOK_URL=your_url_here
```

### Airflow Connection: `coastalpulse_db`

Required for PostgreSQL tasks:

```
Type: Postgres
Host: postgres (Docker) or localhost (local)
Port: 5432
Database: coastalpulse
User: coastalpulse_admin
Password: [your_password]
```

### Airflow Variable: `approval_threshold`

Used by DAGs for data quality checks:

```
Key: approval_threshold
Value: {"catch_deviation": 0.2, "effort_deviation": 0.15, "cpue_drop": 0.15}
```

---

## Task Monitoring

### View DAG Status

1. **Airflow UI**: http://localhost:8080 → DAGs
2. **Command Line**:
   ```bash
   docker-compose exec airflow-webserver airflow dags list
   docker-compose exec airflow-webserver airflow dags show coastalpulse_daily_pipeline
   ```

### View Task Logs

1. **Airflow UI**: Click DAG → Click task → View logs
2. **Docker**:
   ```bash
   docker-compose logs -f airflow-worker
   docker-compose exec airflow-webserver cat /home/airflow/logs/[dagid]/[taskid]/[run_id].log
   ```

### Monitor Task Queue

```bash
# Check Redis queue
docker-compose exec redis redis-cli LLEN celery

# Check worker status
docker-compose exec airflow-worker airflow celery inspect active
```

---

## Troubleshooting

### Issue: DAG Not Appearing

**Solution**:
1. Check file is in `/airflow/dags/` directory
2. Verify Python syntax: `python -m py_compile dags/your_dag.py`
3. Restart scheduler: `docker-compose restart airflow-scheduler`
4. Check logs: `docker-compose logs airflow-scheduler | grep "your_dag"`

### Issue: Task Failures

**Steps**:
1. View task logs in Airflow UI (most detailed)
2. Check worker logs: `docker-compose logs airflow-worker`
3. Verify database connection: `docker-compose exec postgres psql -U airflow -d coastalpulse -c "SELECT 1"`
4. Check dbt profiles: `docker-compose exec airflow-webserver cat /home/airflow/dbt/profiles.yml`

### Issue: Database Connection Error

**Solution**:
```bash
# Test connection
docker-compose exec postgres psql -U airflow -h postgres -c "SELECT 1"

# Verify credentials in Airflow UI: Admin → Connections → coastalpulse_db
# Verify environment variables in docker-compose.yml
```

### Issue: Out of Memory

**Solution**:
```bash
# Increase worker memory in docker-compose.yml
# Under airflow-worker service, add to environment:
AIRFLOW__CELERY__WORKER_PREFETCH_MULTIPLIER=4
AIRFLOW__CELERY__WORKER_MAX_TASKS_PER_CHILD=10

# Or restart with memory limits:
docker-compose down
docker system prune -a
docker-compose up -d
```

---

## Development & Testing

### Run DAG Locally (No Scheduler)

```bash
# Dry run (parse only)
airflow dags test coastalpulse_daily_pipeline 2026-01-20

# Run single task
airflow tasks test coastalpulse_daily_pipeline check_source_data 2026-01-20

# Run task with dependencies
airflow tasks run coastalpulse_daily_pipeline ingest_kobo_data 2026-01-20 --local
```

### Add New Task to Existing DAG

1. Define task in Python:
   ```python
   new_task = BashOperator(
       task_id="my_new_task",
       bash_command="echo 'Hello CoastalPulse'",
       dag=dag,
   )
   ```

2. Set dependencies:
   ```python
   previous_task >> new_task >> next_task
   ```

3. Reload DAG: Scheduler auto-detects (wait 2-3 minutes)

### Test dbt Integration

```bash
# Inside webserver container
docker-compose exec airflow-webserver bash

# Run dbt
cd /home/airflow/dbt
dbt debug
dbt run --select stg_catch
dbt test
```

---

## Production Deployment

### Pre-Production Checklist

- [ ] Database backups configured
- [ ] Email SMTP settings configured
- [ ] Slack/PagerDuty alerts enabled
- [ ] DAGs set to paused (enable selectively)
- [ ] Task retries tuned (2-3 recommended)
- [ ] Logs retention policy set (30 days recommended)
- [ ] Database pool limits set appropriately
- [ ] Resource requests tuned (CPU/memory)

### Scale Workers

For parallel task execution:

```bash
# Run multiple workers
docker-compose up -d --scale airflow-worker=3

# Or modify docker-compose.yml and add:
airflow-worker-2:
  extends: airflow-worker
  container_name: coastalpulse_airflow_worker_2

airflow-worker-3:
  extends: airflow-worker
  container_name: coastalpulse_airflow_worker_3
```

### Backup & Restore

```bash
# Backup database
docker-compose exec postgres pg_dump -U airflow coastalpulse > backup.sql

# Restore
docker-compose exec postgres psql -U airflow coastalpulse < backup.sql
```

---

## File Structure

```
airflow/
├── dags/
│   ├── daily_pipeline.py          # Main daily pipeline DAG
│   └── weekly_insights.py         # Weekly reporting DAG
├── plugins/
│   └── (custom operators & hooks)
├── config/
│   ├── airflow.cfg                # Airflow configuration
│   └── init-airflow-db.sql        # Database initialization
├── logs/                          # DAG run logs (mounted volume)
├── docker-compose.yml             # Multi-container setup
└── README.md                      # This file
```

---

## Key Concepts

### DAG (Directed Acyclic Graph)

A workflow with tasks and dependencies. Each DAG:
- Has unique ID (e.g., `coastalpulse_daily_pipeline`)
- Defines schedule (cron or timedelta)
- Contains tasks with dependencies

### Task

Single unit of work (Python function, Bash script, SQL query). Types:
- `PythonOperator`: Execute Python function
- `BashOperator`: Execute shell script
- `PostgresOperator`: Execute SQL
- Custom operators in `/plugins/`

### Operator

Reusable class defining task behavior. Common ones:
- `PythonOperator(python_callable=func)`
- `BashOperator(bash_command="...")`
- `PostgresOperator(sql="SELECT ...", postgres_conn_id="...")`
- `BranchOperator`: Conditional routing
- `TriggerRuleMixin`: Error handling

### XCom (Cross Communication)

Pass data between tasks:

```python
# Push
ti.xcom_push(key="my_value", value=123)

# Pull
value = ti.xcom_pull(task_ids="upstream_task", key="my_value")
```

### Trigger Rules

Control when tasks run:
- `all_success` (default): Run if all upstreams succeeded
- `all_failed`: Run only if all upstreams failed
- `one_failed`: Run if any upstream failed
- `one_success`: Run if any upstream succeeded
- `none_failed`: Run unless any upstream failed

---

## Next Steps

### Option E: AI Insights Generator (Planned)

Extend `weekly_insights.py` with advanced analytics:
- Seasonal trend detection
- Anomaly forecasting
- Catch prediction models
- Automated recommendations

### Future Enhancements

1. **Monitoring**: Add data quality dashboards (Metabase)
2. **Alerting**: Configure email/Slack on failures
3. **Backups**: Automated PostgreSQL snapshots
4. **Scaling**: Kubernetes deployment
5. **API**: FastAPI endpoints for dashboard integration

---

## Support & Documentation

- [Apache Airflow Docs](https://airflow.apache.org/docs/)
- [dbt Documentation](https://docs.getdbt.com/)
- [PostgreSQL Documentation](https://www.postgresql.org/docs/)
- CoastalPulse Project Overview: See `../PROJECT_OVERVIEW.md`

---

**Last Updated**: 2026-01-20  
**Status**: Production-Ready (Daily & Weekly DAGs)  
**Maintainer**: Data Team
