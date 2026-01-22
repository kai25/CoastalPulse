"""
KoboToolbox Data Ingestion Module
Pulls catch and effort data from KoboToolbox API and loads into PostgreSQL raw schema
"""

import os
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Tuple
import requests
import psycopg2
from psycopg2.extras import execute_values

logger = logging.getLogger(__name__)

class KoboToolboxClient:
    """Client for KoboToolbox REST API"""
    
    def __init__(self, api_key: str, base_url: str = "https://kf.kobotoolbox.org"):
        self.api_key = api_key
        self.base_url = base_url
        self.headers = {
            "Authorization": f"Token {api_key}",
            "Accept": "application/json",
        }
    
    def get_submissions(self, form_id: str, start_date: datetime, end_date: datetime) -> List[Dict]:
        """
        Fetch submissions for catch form between dates.
        
        Args:
            form_id: KoboToolbox form ID (e.g., "abcdef123456")
            start_date: Start date (inclusive)
            end_date: End date (inclusive)
        
        Returns:
            List of submission dictionaries
        """
        logger.info(f"Fetching {form_id} submissions from {start_date} to {end_date}")
        
        url = f"{self.base_url}/api/v2/assets/{form_id}/data/"
        params = {
            "format": "json",
            "query": json.dumps({
                "submission_time": {
                    "$gte": start_date.isoformat(),
                    "$lte": end_date.isoformat(),
                }
            }),
        }
        
        response = requests.get(url, headers=self.headers, params=params)
        response.raise_for_status()
        
        data = response.json()
        logger.info(f"Retrieved {len(data)} submissions")
        
        return data


class CoastalPulseIngestion:
    """Main ingestion orchestrator"""
    
    def __init__(self, kobo_api_key: str, db_host: str, db_user: str, db_password: str, db_name: str):
        self.kobo = KoboToolboxClient(kobo_api_key)
        self.db_host = db_host
        self.db_user = db_user
        self.db_password = db_password
        self.db_name = db_name
    
    def _get_db_connection(self):
        """Create PostgreSQL connection"""
        return psycopg2.connect(
            host=self.db_host,
            user=self.db_user,
            password=self.db_password,
            database=self.db_name,
        )
    
    def ingest_catch_data(self, form_id: str, start_date: datetime, end_date: datetime) -> Dict:
        """
        Ingest catch data from KoboToolbox.
        
        Args:
            form_id: KoboToolbox form ID for catch form
            start_date: Start date
            end_date: End date
        
        Returns:
            {catch_count: int, errors: []}
        """
        logger.info("Starting catch data ingestion...")
        
        # Fetch from KoboToolbox
        submissions = self.kobo.get_submissions(form_id, start_date, end_date)
        
        # Transform
        records = self._transform_catch_submissions(submissions)
        logger.info(f"Transformed {len(records)} catch records")
        
        # Load into PostgreSQL
        loaded_count = self._load_catch_records(records)
        logger.info(f"Loaded {loaded_count} catch records into raw.raw_catch")
        
        return {
            "catch_count": loaded_count,
            "errors": [],
        }
    
    def ingest_effort_data(self, form_id: str, start_date: datetime, end_date: datetime) -> Dict:
        """
        Ingest effort data from KoboToolbox.
        
        Args:
            form_id: KoboToolbox form ID for effort form
            start_date: Start date
            end_date: End date
        
        Returns:
            {effort_count: int, errors: []}
        """
        logger.info("Starting effort data ingestion...")
        
        # Fetch from KoboToolbox
        submissions = self.kobo.get_submissions(form_id, start_date, end_date)
        
        # Transform
        records = self._transform_effort_submissions(submissions)
        logger.info(f"Transformed {len(records)} effort records")
        
        # Load into PostgreSQL
        loaded_count = self._load_effort_records(records)
        logger.info(f"Loaded {loaded_count} effort records into raw.raw_effort")
        
        return {
            "effort_count": loaded_count,
            "errors": [],
        }
    
    def _transform_catch_submissions(self, submissions: List[Dict]) -> List[Tuple]:
        """Transform KoboToolbox catch submissions to DB format"""
        records = []
        
        for sub in submissions:
            try:
                record = (
                    sub.get("submission_id"),  # submission_id UUID
                    sub.get("_submission_time", datetime.now()),  # submission_date
                    sub.get("village_name", "Unknown"),  # village_name
                    sub.get("fisher_name"),  # fisher_name
                    sub.get("fisher_id"),  # fisher_id
                    sub.get("species_name"),  # species_name
                    float(sub.get("catch_kg", 0)),  # catch_kg
                    int(sub.get("catch_count", 0)),  # catch_count
                    sub.get("gear_type"),  # gear_type
                    sub.get("notes"),  # notes
                    "kobo_api",  # ingestion_source
                )
                records.append(record)
            except Exception as e:
                logger.error(f"Error transforming catch submission {sub.get('submission_id')}: {e}")
        
        return records
    
    def _transform_effort_submissions(self, submissions: List[Dict]) -> List[Tuple]:
        """Transform KoboToolbox effort submissions to DB format"""
        records = []
        
        for sub in submissions:
            try:
                record = (
                    sub.get("submission_id"),  # submission_id UUID
                    sub.get("_submission_time", datetime.now()),  # submission_date
                    sub.get("village_name", "Unknown"),  # village_name
                    sub.get("fisher_name"),  # fisher_name
                    int(sub.get("num_boats", 0)),  # num_boats
                    int(sub.get("num_fishers", 0)),  # num_fishers
                    float(sub.get("effort_hours", 0)),  # effort_hours
                    sub.get("fishing_method"),  # fishing_method
                    sub.get("weather_condition"),  # weather_condition
                    sub.get("notes"),  # notes
                    "kobo_api",  # ingestion_source
                )
                records.append(record)
            except Exception as e:
                logger.error(f"Error transforming effort submission {sub.get('submission_id')}: {e}")
        
        return records
    
    def _load_catch_records(self, records: List[Tuple]) -> int:
        """Load catch records into PostgreSQL"""
        sql = """
            INSERT INTO raw.raw_catch 
            (submission_id, submission_date, village_name, fisher_name, fisher_id, 
             species_name, catch_kg, catch_count, gear_type, notes, ingestion_source)
            VALUES %s
            ON CONFLICT (submission_id) DO NOTHING
            RETURNING id;
        """
        
        conn = self._get_db_connection()
        try:
            with conn.cursor() as cur:
                execute_values(cur, sql, records)
                count = cur.rowcount
                conn.commit()
                return count
        finally:
            conn.close()
    
    def _load_effort_records(self, records: List[Tuple]) -> int:
        """Load effort records into PostgreSQL"""
        sql = """
            INSERT INTO raw.raw_effort 
            (submission_id, submission_date, village_name, fisher_name, 
             num_boats, num_fishers, effort_hours, fishing_method, weather_condition, 
             notes, ingestion_source)
            VALUES %s
            ON CONFLICT (submission_id) DO NOTHING
            RETURNING id;
        """
        
        conn = self._get_db_connection()
        try:
            with conn.cursor() as cur:
                execute_values(cur, sql, records)
                count = cur.rowcount
                conn.commit()
                return count
        finally:
            conn.close()


def ingest_catch_and_effort(
    start_date: datetime,
    end_date: datetime,
    kobo_api_key: str = None,
    db_host: str = "localhost",
    db_user: str = "coastalpulse_admin",
    db_password: str = None,
    db_name: str = "coastalpulse",
) -> Dict:
    """
    Main ingestion function called by Airflow DAG.
    
    Returns:
        {
            "catch_count": int,
            "effort_count": int,
            "errors": [],
        }
    """
    kobo_api_key = kobo_api_key or os.getenv("KOBO_API_KEY")
    db_password = db_password or os.getenv("DB_PASSWORD")
    
    if not kobo_api_key:
        raise ValueError("KOBO_API_KEY not set")
    if not db_password:
        raise ValueError("DB_PASSWORD not set")
    
    ingestion = CoastalPulseIngestion(kobo_api_key, db_host, db_user, db_password, db_name)
    
    catch_result = ingestion.ingest_catch_data("catch_form_id", start_date, end_date)
    effort_result = ingestion.ingest_effort_data("effort_form_id", start_date, end_date)
    
    return {
        "catch_count": catch_result["catch_count"],
        "effort_count": effort_result["effort_count"],
        "errors": catch_result["errors"] + effort_result["errors"],
    }


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    # Example usage
    result = ingest_catch_and_effort(
        start_date=datetime.now() - timedelta(days=1),
        end_date=datetime.now(),
    )
    print(result)
