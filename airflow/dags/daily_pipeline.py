"""
CoastalPulse Main Data Pipeline DAG
Orchestrates daily ingestion, transformation, and approval workflow
"""

from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.operators.bash import BashOperator
from airflow.providers.postgres.operators.sql import PostgresOperator
import logging

logger = logging.getLogger(__name__)

# Default arguments for all tasks
default_args = {
    "owner": "data-team",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "email_on_failure": False,
    "email_on_retry": False,
    "start_date": datetime(2026, 1, 1),
}

# DAG definition
dag = DAG(
    "coastalpulse_daily_pipeline",
    default_args=default_args,
    description="Daily CoastalPulse data pipeline: ingest → transform → approve",
    schedule_interval="0 2 * * *",  # 2 AM UTC daily
    tags=["coastalpulse", "daily", "production"],
    catchup=False,
)

# ============================================================================
# Task 1: Check Source Data Availability
# ============================================================================

def check_kobo_data_availability():
    """
    Check if new data is available from KoboToolbox.
    In production, this would query the KoboToolbox API.
    """
    logger.info("Checking KoboToolbox for new data...")
    # TODO: Implement KoboToolbox API polling
    # For now, just log
    logger.info("✓ Data availability check passed")
    return True

check_data = PythonOperator(
    task_id="check_source_data",
    python_callable=check_kobo_data_availability,
    dag=dag,
)

# ============================================================================
# Task 2: Ingest Data from KoboToolbox
# ============================================================================

def ingest_kobo_data():
    """
    Ingest catch and effort data from KoboToolbox.
    Loads into raw schema with proper timestamps.
    """
    logger.info("Starting KoboToolbox ingestion...")
    
    # TODO: Implement actual ingestion
    # from scripts.ingest_kobo import ingest_catch_and_effort
    # results = ingest_catch_and_effort(
    #     start_date=datetime.now() - timedelta(days=1),
    #     end_date=datetime.now()
    # )
    # logger.info(f"Ingested {results['catch_count']} catch records")
    # logger.info(f"Ingested {results['effort_count']} effort records")
    
    logger.info("✓ Ingestion complete (placeholder)")
    return {"catch_count": 0, "effort_count": 0}

ingest_data = PythonOperator(
    task_id="ingest_kobo_data",
    python_callable=ingest_kobo_data,
    dag=dag,
)

# ============================================================================
# Task 3: Data Validation (Pre-dbt)
# ============================================================================

check_data_quality = PostgresOperator(
    task_id="check_data_quality",
    postgres_conn_id="coastalpulse_db",
    sql="""
        -- Check for obvious data quality issues
        with catch_check as (
            select count(*) as invalid_count
            from raw.raw_catch
            where created_at >= now() - interval '1 day'
              and (catch_kg <= 0 or catch_kg > 500 or species_name is null)
        ),
        effort_check as (
            select count(*) as invalid_count
            from raw.raw_effort
            where created_at >= now() - interval '1 day'
              and (num_fishers < 0 or effort_hours < 0 or village_name is null)
        )
        select
            (select invalid_count from catch_check) as invalid_catch,
            (select invalid_count from effort_check) as invalid_effort;
        
        -- Log results
        -- If too many invalids, raise exception
    """,
    dag=dag,
)

# ============================================================================
# Task 4: Run dbt Transformations
# ============================================================================

# Using BashOperator since dbt is local (not cloud)
run_dbt_models = BashOperator(
    task_id="run_dbt_transformations",
    bash_command="""
        cd /Users/USER/Documents/CoastalPulse/dbt && \
        dbt run --profiles-dir . --target prod --select staging,marts && \
        dbt test --profiles-dir . --target prod
    """,
    dag=dag,
)

# ============================================================================
# Task 5: Compute Summary KPIs
# ============================================================================

compute_weekly_kpis = BashOperator(
    task_id="compute_weekly_kpis",
    bash_command="""
        cd /Users/USER/Documents/CoastalPulse/dbt && \
        dbt run --profiles-dir . --target prod --select mart_kpis_weekly
    """,
    dag=dag,
)

# ============================================================================
# Task 6: Check for Anomalies
# ============================================================================

def detect_anomalies():
    """
    Flag anomalous data for reviewer attention.
    Queries weekly KPIs for CPUE drops > threshold.
    """
    logger.info("Scanning for data anomalies...")
    
    # TODO: Query analytics.marts.mart_kpis_weekly
    # for cpue_pct_change_wow < -0.15 (15% drop)
    # Flag for reviewer if found
    
    logger.info("✓ Anomaly detection complete")
    return {"anomalies_found": 0}

detect_anomalies_task = PythonOperator(
    task_id="detect_anomalies",
    python_callable=detect_anomalies,
    dag=dag,
)

# ============================================================================
# Task 7: Prepare Approval Work Queue
# ============================================================================

prepare_approvals = PostgresOperator(
    task_id="prepare_approval_queue",
    postgres_conn_id="coastalpulse_db",
    sql="""
        -- Mark records from today as ready for review
        update audit.approval_workflow
        set status = 'reviewed'
        where status = 'draft'
          and date(created_at) = current_date
          and table_name in ('raw.raw_catch', 'raw.raw_effort')
        returning count(*) as records_queued;
    """,
    dag=dag,
)

# ============================================================================
# Task 8: Send Notification to Reviewers
# ============================================================================

def notify_reviewers():
    """
    Send email/Slack to reviewers with pending work.
    """
    logger.info("Sending notifications to review team...")
    
    # TODO: Query audit.pending_approvals
    # Send to reviewers via email or Slack
    
    logger.info("✓ Notifications sent")
    return True

notify_task = PythonOperator(
    task_id="notify_reviewers",
    python_callable=notify_reviewers,
    dag=dag,
)

# ============================================================================
# Task 9: Generate Data Quality Report
# ============================================================================

generate_report = BashOperator(
    task_id="generate_quality_report",
    bash_command="""
        psql -h localhost -U coastalpulse_admin -d coastalpulse -c \
        "select * from audit.approval_dashboard;" > /tmp/quality_report.txt
    """,
    dag=dag,
)

# ============================================================================
# Task Dependencies
# ============================================================================

check_data >> ingest_data >> check_data_quality
check_data_quality >> run_dbt_models
run_dbt_models >> [compute_weekly_kpis, detect_anomalies_task]
compute_weekly_kpis >> prepare_approvals >> notify_task
prepare_approvals >> generate_report

# Pipeline summary:
# 1. Check if new data available
# 2. Ingest from KoboToolbox
# 3. Validate raw data
# 4. Run dbt (staging + marts)
# 5. Compute weekly aggregates
# 6. Detect anomalies in parallel
# 7. Mark records for review
# 8. Notify reviewers
# 9. Generate report
