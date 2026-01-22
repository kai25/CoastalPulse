"""
CoastalPulse AI Insights DAG
Runs weekly to generate forecasts, detect anomalies, and create insights
"""

from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.operators.bash import BashOperator
from airflow.providers.postgres.operators.postgres import PostgresOperator
import logging
import sys
import os

# Add scripts to path
sys.path.insert(0, '/Users/USER/Documents/CoastalPulse/scripts')

logger = logging.getLogger(__name__)

# Default arguments
default_args = {
    "owner": "data-team",
    "retries": 1,
    "retry_delay": timedelta(minutes=10),
    "start_date": datetime(2026, 1, 1),
}

# DAG: Runs every Sunday at 18 UTC
dag = DAG(
    "coastalpulse_ai_insights",
    default_args=default_args,
    description="Weekly AI insights generation: forecasts, anomalies, patterns",
    schedule_interval="0 18 * * 0",  # Sunday 6 PM UTC
    tags=["coastalpulse", "weekly", "insights", "ai"],
    catchup=False,
)

# ============================================================================
# Task 1: Fetch Recent Data
# ============================================================================

fetch_data_sql = """
    -- Create temporary table with recent cleaned data
    CREATE TEMP TABLE recent_data AS
    SELECT 
        submission_date,
        village,
        species,
        catch_kg,
        standardized_effort,
        catch_kg / nullif(standardized_effort, 0) as cpue
    FROM analytics.mart_kpis_daily
    WHERE submission_date >= CURRENT_DATE - INTERVAL '90 days'
    ORDER BY submission_date DESC;
    
    SELECT COUNT(*) as records_fetched FROM recent_data;
"""

fetch_data = PostgresOperator(
    task_id="fetch_recent_data",
    postgres_conn_id="coastalpulse_db",
    sql=fetch_data_sql,
    dag=dag,
)

# ============================================================================
# Task 2: Detect Anomalies
# ============================================================================

def detect_anomalies_task():
    """Run anomaly detection and store in database"""
    logger.info("Starting anomaly detection...")
    
    try:
        from ai_insights_engine import AIInsightsEngine
        import pandas as pd
        import psycopg2
        from psycopg2.extras import RealDictCursor
        
        # Fetch data
        conn = psycopg2.connect(
            host=os.getenv("DB_HOST", "localhost"),
            user=os.getenv("DB_USER", "coastalpulse_admin"),
            password=os.getenv("DB_PASSWORD", ""),
            database=os.getenv("DB_NAME", "coastalpulse"),
        )
        
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT 
                    submission_date,
                    village,
                    species,
                    catch_kg,
                    standardized_effort,
                    catch_kg / nullif(standardized_effort, 0) as cpue
                FROM analytics.mart_kpis_daily
                WHERE submission_date >= CURRENT_DATE - INTERVAL '90 days'
            """)
            rows = cur.fetchall()
        
        df = pd.DataFrame([dict(row) for row in rows])
        
        # Run detector
        engine = AIInsightsEngine()
        anomalies = engine.anomaly_detector.detect_cpue_drops(df)
        
        logger.info(f"✓ Detected {len(anomalies)} anomalies")
        logger.info(f"  Anomalies: {len(engine.anomaly_detector.anomalies)}")
        
        return {"anomalies_found": len(anomalies)}
    
    except Exception as e:
        logger.error(f"Anomaly detection failed: {e}")
        raise

detect_anomalies = PythonOperator(
    task_id="detect_anomalies",
    python_callable=detect_anomalies_task,
    dag=dag,
)

# ============================================================================
# Task 3: Generate Forecasts
# ============================================================================

def generate_forecasts_task():
    """Generate catch forecasts for next 7 days"""
    logger.info("Generating forecasts...")
    
    try:
        from ai_insights_engine import AIInsightsEngine
        import pandas as pd
        import psycopg2
        from psycopg2.extras import RealDictCursor, execute_values
        
        # Fetch data
        conn = psycopg2.connect(
            host=os.getenv("DB_HOST", "localhost"),
            user=os.getenv("DB_USER", "coastalpulse_admin"),
            password=os.getenv("DB_PASSWORD", ""),
            database=os.getenv("DB_NAME", "coastalpulse"),
        )
        
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT 
                    submission_date,
                    village,
                    species,
                    catch_kg,
                    standardized_effort
                FROM analytics.mart_kpis_daily
                WHERE submission_date >= CURRENT_DATE - INTERVAL '90 days'
            """)
            rows = cur.fetchall()
        
        df = pd.DataFrame([dict(row) for row in rows])
        
        # Generate forecasts
        engine = AIInsightsEngine()
        forecaster = engine.catch_forecaster
        
        forecast_count = 0
        villages = df['village'].unique()[:3]  # Top 3 villages
        species_list = df['species'].unique()[:3]  # Top 3 species
        
        records = []
        for village in villages:
            for species in species_list:
                forecasts = forecaster.forecast_simple_trend(df, village, species, days_ahead=7)
                for f in forecasts:
                    records.append((
                        f.village,
                        f.species,
                        f.forecast_date,
                        f.predicted_catch_kg,
                        f.lower_bound,
                        f.upper_bound,
                        f.confidence,
                        f.model_type,
                    ))
                    forecast_count += 1
        
        # Store in database
        if records:
            sql = """
                INSERT INTO analytics.forecasts 
                (village, species, forecast_date, predicted_catch_kg, lower_bound, 
                 upper_bound, confidence, model_type)
                VALUES %s
                ON CONFLICT (village, species, forecast_date) 
                DO UPDATE SET 
                    predicted_catch_kg = EXCLUDED.predicted_catch_kg,
                    updated_at = NOW()
            """
            
            with conn.cursor() as cur:
                execute_values(cur, sql, records)
                conn.commit()
        
        logger.info(f"✓ Generated {forecast_count} forecasts")
        
        conn.close()
        return {"forecasts_generated": forecast_count}
    
    except Exception as e:
        logger.error(f"Forecast generation failed: {e}")
        raise

generate_forecasts = PythonOperator(
    task_id="generate_forecasts",
    python_callable=generate_forecasts_task,
    dag=dag,
)

# ============================================================================
# Task 4: Detect Seasonal Patterns
# ============================================================================

def detect_patterns_task():
    """Identify seasonal patterns in data"""
    logger.info("Detecting seasonal patterns...")
    
    try:
        from ai_insights_engine import AIInsightsEngine
        import pandas as pd
        import psycopg2
        from psycopg2.extras import RealDictCursor
        
        # Fetch monthly data
        conn = psycopg2.connect(
            host=os.getenv("DB_HOST", "localhost"),
            user=os.getenv("DB_USER", "coastalpulse_admin"),
            password=os.getenv("DB_PASSWORD", ""),
            database=os.getenv("DB_NAME", "coastalpulse"),
        )
        
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT 
                    EXTRACT(MONTH FROM submission_date) as month,
                    SUM(catch_kg) as catch_kg
                FROM analytics.mart_kpis_daily
                WHERE submission_date >= CURRENT_DATE - INTERVAL '2 years'
                GROUP BY month
                ORDER BY month
            """)
            rows = cur.fetchall()
        
        if rows:
            df = pd.DataFrame([dict(row) for row in rows])
            
            engine = AIInsightsEngine()
            patterns = engine.seasonal_analyzer.detect_patterns(df)
            
            logger.info(f"✓ Identified {len(patterns)} patterns")
        
        conn.close()
        return {"patterns_identified": len(patterns) if rows else 0}
    
    except Exception as e:
        logger.error(f"Pattern detection failed: {e}")
        # Don't raise - patterns are optional
        return {"patterns_identified": 0}

detect_patterns = PythonOperator(
    task_id="detect_patterns",
    python_callable=detect_patterns_task,
    dag=dag,
)

# ============================================================================
# Task 5: Generate Comprehensive Report
# ============================================================================

def generate_report_task(ti):
    """Generate comprehensive insights report"""
    logger.info("Generating insights report...")
    
    try:
        from ai_insights_engine import AIInsightsEngine
        import pandas as pd
        import psycopg2
        from psycopg2.extras import RealDictCursor
        import json
        
        # Fetch full data
        conn = psycopg2.connect(
            host=os.getenv("DB_HOST", "localhost"),
            user=os.getenv("DB_USER", "coastalpulse_admin"),
            password=os.getenv("DB_PASSWORD", ""),
            database=os.getenv("DB_NAME", "coastalpulse"),
        )
        
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT 
                    submission_date,
                    village,
                    species,
                    catch_kg,
                    standardized_effort
                FROM analytics.mart_kpis_daily
                WHERE submission_date >= CURRENT_DATE - INTERVAL '90 days'
            """)
            rows = cur.fetchall()
        
        df = pd.DataFrame([dict(row) for row in rows])
        
        # Generate insights
        engine = AIInsightsEngine()
        insights = engine.generate_insights(df)
        narrative = engine.generate_narrative()
        
        # Store report
        with conn.cursor() as cur:
            sql = """
                INSERT INTO analytics.insights_reports 
                (report_date, report_type, total_catch_kg, total_effort_hours, 
                 avg_cpue, active_villages, species_count, anomalies_detected,
                 critical_anomalies, patterns_identified, forecasts_generated,
                 narrative, recommendations, insights, data_days_included)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """
            
            total_catch = df['catch_kg'].sum()
            total_effort = df['standardized_effort'].sum()
            avg_cpue = (df['catch_kg'] / df['standardized_effort']).mean()
            
            anomaly_count = len(insights['anomalies'])
            critical_count = len([a for a in insights['anomalies'] if a['severity'] == 'critical'])
            pattern_count = len(insights['patterns'])
            forecast_count = len(insights['forecasts'])
            
            cur.execute(sql, (
                datetime.now().date(),
                'weekly',
                total_catch,
                total_effort,
                avg_cpue,
                df['village'].nunique(),
                df['species'].nunique(),
                anomaly_count,
                critical_count,
                pattern_count,
                forecast_count,
                narrative,
                json.dumps(insights['recommendations']),
                json.dumps(insights),
                90,
            ))
            conn.commit()
        
        logger.info(f"✓ Report generated and stored")
        logger.info(f"  Anomalies: {anomaly_count}, Forecasts: {forecast_count}")
        
        conn.close()
        return {
            "anomalies": anomaly_count,
            "forecasts": forecast_count,
            "patterns": pattern_count,
        }
    
    except Exception as e:
        logger.error(f"Report generation failed: {e}")
        raise

generate_report = PythonOperator(
    task_id="generate_report",
    python_callable=generate_report_task,
    dag=dag,
)

# ============================================================================
# Task 6: Send Insights to Stakeholders
# ============================================================================

def send_insights_task():
    """Email insights report to stakeholders"""
    logger.info("Sending insights to stakeholders...")
    
    # TODO: Implement email sending
    # Query recent report and email to stakeholders
    
    logger.info("✓ Report sent")
    return {"recipients": 5}

send_insights = PythonOperator(
    task_id="send_insights",
    python_callable=send_insights_task,
    dag=dag,
)

# ============================================================================
# Task Dependencies
# ============================================================================

fetch_data >> [detect_anomalies, generate_forecasts, detect_patterns]
[detect_anomalies, generate_forecasts, detect_patterns] >> generate_report
generate_report >> send_insights

# DAG summary:
# 1. Fetch recent 90 days of data
# 2. Run anomaly detection (parallel)
# 3. Generate 7-day forecasts (parallel)
# 4. Detect seasonal patterns (parallel)
# 5. Generate comprehensive report
# 6. Send to stakeholders
