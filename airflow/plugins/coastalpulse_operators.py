"""
Airflow utilities for CoastalPulse
Custom operators, sensors, and helper functions
"""

from airflow.models import BaseOperator
from airflow.utils.decorators import poke_mode_only
from airflow.sensors.base import BaseSensorOperator
from airflow.exceptions import AirflowException
import logging

logger = logging.getLogger(__name__)


class DBTOperator(BaseOperator):
    """
    Custom operator to run dbt commands with error handling.
    
    Example:
        dbt_run = DBTOperator(
            task_id="run_staging_models",
            dbt_command="run --select staging",
            dbt_dir="/home/airflow/dbt",
        )
    """
    
    ui_color = "#3498db"  # Blue
    template_fields = ["dbt_command"]
    
    def __init__(
        self,
        dbt_command: str,
        dbt_dir: str = "/home/airflow/dbt",
        profiles_dir: str = None,
        target: str = "prod",
        *args,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self.dbt_command = dbt_command
        self.dbt_dir = dbt_dir
        self.profiles_dir = profiles_dir or dbt_dir
        self.target = target
    
    def execute(self, context):
        """Execute dbt command"""
        from subprocess import run, PIPE, CalledProcessError
        
        cmd = (
            f"cd {self.dbt_dir} && "
            f"dbt {self.dbt_command} "
            f"--profiles-dir {self.profiles_dir} "
            f"--target {self.target}"
        )
        
        logger.info(f"Executing: {cmd}")
        
        result = run(cmd, shell=True, capture_output=True, text=True)
        
        if result.returncode != 0:
            logger.error(f"dbt command failed: {result.stderr}")
            raise AirflowException(f"dbt command failed with return code {result.returncode}")
        
        logger.info(result.stdout)
        return {"status": "success", "output": result.stdout}


class PostgresHealthCheckSensor(BaseSensorOperator):
    """
    Sensor to check PostgreSQL database connectivity.
    
    Example:
        db_ready = PostgresHealthCheckSensor(
            task_id="check_db_health",
            postgres_conn_id="coastalpulse_db",
        )
    """
    
    ui_color = "#71c8d1"  # Cyan
    
    def __init__(self, postgres_conn_id: str = "coastalpulse_db", *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.postgres_conn_id = postgres_conn_id
    
    @poke_mode_only
    def poke(self, context):
        """Check database connectivity"""
        from airflow.providers.postgres.hooks.postgres import PostgresHook
        
        try:
            hook = PostgresHook(postgres_conn_id=self.postgres_conn_id)
            conn = hook.get_conn()
            cur = conn.cursor()
            cur.execute("SELECT 1")
            cur.close()
            conn.close()
            logger.info("✓ Database health check passed")
            return True
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            return False


def check_for_new_data(kobo_api_key: str, form_id: str = None) -> bool:
    """
    Check if new data is available in KoboToolbox.
    Used by sensors in DAGs.
    """
    from datetime import datetime, timedelta
    
    try:
        # TODO: Implement KoboToolbox polling
        # If new submissions exist in last 1 hour, return True
        logger.info(f"Checking KoboToolbox for new data in {form_id}...")
        return True  # Placeholder
    except Exception as e:
        logger.error(f"Error checking data availability: {e}")
        return False


def generate_data_quality_report(postgres_conn_id: str = "coastalpulse_db") -> str:
    """
    Generate data quality report from PostgreSQL audit tables.
    """
    from airflow.providers.postgres.hooks.postgres import PostgresHook
    
    try:
        hook = PostgresHook(postgres_conn_id=postgres_conn_id)
        
        # Query audit stats
        sql = """
            SELECT 
                table_name,
                COUNT(*) as total_changes,
                COUNT(DISTINCT record_id) as unique_records,
                COUNT(DISTINCT changed_by) as users_modified,
                SUM(CASE WHEN status = 'approved' THEN 1 ELSE 0 END) as approved_records,
                SUM(CASE WHEN status = 'draft' THEN 1 ELSE 0 END) as pending_records
            FROM audit.audit_log
            WHERE changed_at >= NOW() - INTERVAL '1 day'
            GROUP BY table_name
            ORDER BY total_changes DESC;
        """
        
        conn = hook.get_conn()
        cur = conn.cursor()
        cur.execute(sql)
        rows = cur.fetchall()
        
        report = "Data Quality Summary (Last 24h)\n"
        report += "=" * 60 + "\n"
        for row in rows:
            report += f"{row[0]}: {row[1]} changes, {row[2]} records, {row[3]} users, "
            report += f"{row[4]} approved, {row[5]} pending\n"
        
        cur.close()
        conn.close()
        
        logger.info(report)
        return report
    
    except Exception as e:
        logger.error(f"Error generating quality report: {e}")
        return ""
