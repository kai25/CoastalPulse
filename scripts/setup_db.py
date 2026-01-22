#!/usr/bin/env python3
"""
CoastalPulse Database Setup Script

Initializes the PostgreSQL database with:
- Raw data schema (catch, effort tables)
- Audit trail (audit_log, approval_workflow, triggers)
- Role-based access control (RBAC with RLS policies)
- Sample data for testing

Usage:
    python setup_db.py              # Interactive setup
    python setup_db.py --host localhost --user postgres --password secret
    python setup_db.py --env .env   # Load from .env file
"""

import os
import sys
import argparse
import logging
from pathlib import Path
from typing import Optional

try:
    import psycopg2
    from psycopg2 import sql
except ImportError:
    print("Error: psycopg2 not installed. Run: pip install psycopg2-binary")
    sys.exit(1)

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class DatabaseSetup:
    """Manages CoastalPulse database initialization."""

    def __init__(
        self,
        host: str = "localhost",
        port: int = 5432,
        user: str = "postgres",
        password: str = "",
        database: str = "coastalpulse",
        dbname_initial: str = "postgres",
    ):
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.database = database
        self.dbname_initial = dbname_initial
        self.conn = None

    def _get_connection(self, dbname: str = None) -> psycopg2.extensions.connection:
        """Establish database connection."""
        dbname = dbname or self.database
        try:
            logger.info(f"Connecting to {self.host}:{self.port}/{dbname} as {self.user}")
            conn = psycopg2.connect(
                host=self.host,
                port=self.port,
                user=self.user,
                password=self.password,
                database=dbname,
            )
            conn.autocommit = False
            return conn
        except psycopg2.Error as e:
            logger.error(f"Connection failed: {e}")
            raise

    def _execute_sql_file(
        self,
        filepath: str,
        conn: Optional[psycopg2.extensions.connection] = None,
    ) -> None:
        """Execute SQL file against database."""
        if conn is None:
            conn = self.conn

        sql_path = Path(filepath)
        if not sql_path.exists():
            raise FileNotFoundError(f"SQL file not found: {filepath}")

        logger.info(f"Executing: {sql_path.name}")
        
        with open(sql_path, 'r') as f:
            sql_content = f.read()

        try:
            with conn.cursor() as cur:
                cur.execute(sql_content)
            conn.commit()
            logger.info(f"✓ {sql_path.name} completed")
        except psycopg2.Error as e:
            conn.rollback()
            logger.error(f"SQL execution failed: {e}")
            raise

    def create_database(self) -> None:
        """Create coastalpulse database if it doesn't exist."""
        logger.info("Step 1: Creating database (if needed)")
        
        # Connect to postgres db to create coastalpulse
        conn = self._get_connection(self.dbname_initial)
        
        try:
            with conn.cursor() as cur:
                # Check if database exists
                cur.execute(
                    "SELECT 1 FROM pg_database WHERE datname = %s",
                    (self.database,)
                )
                if cur.fetchone():
                    logger.info(f"Database '{self.database}' already exists")
                else:
                    logger.info(f"Creating database '{self.database}'")
                    cur.execute(sql.SQL("CREATE DATABASE {}").format(
                        sql.Identifier(self.database)
                    ))
                    logger.info(f"✓ Database '{self.database}' created")
            conn.commit()
        except psycopg2.Error as e:
            conn.rollback()
            logger.error(f"Failed to create database: {e}")
            raise
        finally:
            conn.close()

    def enable_postgis(self) -> None:
        """Enable PostGIS extension for spatial data."""
        logger.info("Step 2: Enabling PostGIS extension")
        
        conn = self._get_connection()
        try:
            with conn.cursor() as cur:
                try:
                    cur.execute("CREATE EXTENSION IF NOT EXISTS postgis;")
                    conn.commit()
                    logger.info("✓ PostGIS extension enabled")
                except psycopg2.Error as e:
                    if "does not exist" in str(e).lower():
                        logger.warning("PostGIS not available (optional). Continuing without spatial support.")
                        conn.rollback()
                    else:
                        raise
        finally:
            conn.close()

    def setup_schema(self) -> None:
        """Execute schema setup scripts."""
        logger.info("Step 3: Setting up database schema")
        
        self.conn = self._get_connection()
        
        try:
            sql_dir = Path(__file__).parent.parent / "sql"
            
            schema_files = [
                "01_raw_schema.sql",
                "02_audit_schema.sql",
                "03_rbac.sql",
            ]
            
            for sql_file in schema_files:
                filepath = sql_dir / sql_file
                self._execute_sql_file(str(filepath), self.conn)
        finally:
            self.conn.close()

    def load_sample_data(self) -> None:
        """Load sample data for testing."""
        logger.info("Step 4: Loading sample data")
        
        self.conn = self._get_connection()
        
        try:
            sql_dir = Path(__file__).parent.parent / "sql"
            self._execute_sql_file(str(sql_dir / "04_sample_data.sql"), self.conn)
        finally:
            self.conn.close()

    def verify_setup(self) -> None:
        """Verify database setup was successful."""
        logger.info("Step 5: Verifying setup")
        
        conn = self._get_connection()
        
        try:
            with conn.cursor() as cur:
                # Check schemas
                cur.execute("""
                    SELECT schema_name FROM information_schema.schemata
                    WHERE schema_name IN ('raw', 'audit', 'analytics')
                    ORDER BY schema_name
                """)
                schemas = [row[0] for row in cur.fetchall()]
                logger.info(f"Schemas created: {', '.join(schemas)}")
                
                # Check raw tables
                cur.execute("""
                    SELECT table_name FROM information_schema.tables
                    WHERE table_schema = 'raw'
                    ORDER BY table_name
                """)
                raw_tables = [row[0] for row in cur.fetchall()]
                logger.info(f"Raw tables: {', '.join(raw_tables)}")
                
                # Check audit tables
                cur.execute("""
                    SELECT table_name FROM information_schema.tables
                    WHERE table_schema = 'audit'
                    ORDER BY table_name
                """)
                audit_tables = [row[0] for row in cur.fetchall()]
                logger.info(f"Audit tables: {', '.join(audit_tables)}")
                
                # Check roles
                cur.execute("""
                    SELECT rolname FROM pg_roles
                    WHERE rolname LIKE 'coastalpulse_%'
                    ORDER BY rolname
                """)
                roles = [row[0] for row in cur.fetchall()]
                logger.info(f"Roles created: {', '.join(roles)}")
                
                # Check sample data
                cur.execute("SELECT count(*) FROM raw.raw_catch")
                catch_count = cur.fetchone()[0]
                logger.info(f"Sample catch records: {catch_count}")
                
                cur.execute("SELECT count(*) FROM raw.raw_effort")
                effort_count = cur.fetchone()[0]
                logger.info(f"Sample effort records: {effort_count}")
                
                cur.execute("SELECT count(*) FROM audit.audit_log")
                audit_count = cur.fetchone()[0]
                logger.info(f"Audit log entries: {audit_count}")
                
        finally:
            conn.close()

    def run_setup(self) -> None:
        """Execute full setup pipeline."""
        try:
            logger.info("="*60)
            logger.info("CoastalPulse Database Setup")
            logger.info("="*60)
            
            self.create_database()
            self.enable_postgis()
            self.setup_schema()
            self.load_sample_data()
            self.verify_setup()
            
            logger.info("="*60)
            logger.info("✓ Setup completed successfully!")
            logger.info("="*60)
            logger.info("\nNext steps:")
            logger.info("1. Create application users:")
            logger.info("   createuser -P coastalpulse_viewer    # create with password")
            logger.info("   createuser -P coastalpulse_editor")
            logger.info("   createuser -P coastalpulse_reviewer")
            logger.info("   createuser -P coastalpulse_admin")
            logger.info("\n2. Configure dbt:")
            logger.info("   cd dbt && dbt debug")
            logger.info("\n3. Run dbt models:")
            logger.info("   dbt run")
            
        except Exception as e:
            logger.error(f"Setup failed: {e}")
            sys.exit(1)


def load_env_file(filepath: str) -> dict:
    """Load environment variables from .env file."""
    env_vars = {}
    with open(filepath, 'r') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#'):
                key, value = line.split('=', 1)
                env_vars[key.strip()] = value.strip().strip('"\'')
    return env_vars


def main():
    parser = argparse.ArgumentParser(
        description="CoastalPulse Database Setup"
    )
    parser.add_argument(
        "--host",
        default=os.getenv("DB_HOST", "localhost"),
        help="Database host (default: localhost)"
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.getenv("DB_PORT", "5432")),
        help="Database port (default: 5432)"
    )
    parser.add_argument(
        "--user",
        default=os.getenv("DB_USER", "postgres"),
        help="Database user (default: postgres)"
    )
    parser.add_argument(
        "--password",
        default=os.getenv("DB_PASSWORD", ""),
        help="Database password"
    )
    parser.add_argument(
        "--database",
        default=os.getenv("DB_NAME", "coastalpulse"),
        help="Database name (default: coastalpulse)"
    )
    parser.add_argument(
        "--env",
        help="Load credentials from .env file"
    )
    parser.add_argument(
        "--skip-sample-data",
        action="store_true",
        help="Skip loading sample data"
    )

    args = parser.parse_args()

    # Load from .env if provided
    if args.env:
        env_vars = load_env_file(args.env)
        args.host = env_vars.get("DB_HOST", args.host)
        args.port = int(env_vars.get("DB_PORT", args.port))
        args.user = env_vars.get("DB_USER", args.user)
        args.password = env_vars.get("DB_PASSWORD", args.password)
        args.database = env_vars.get("DB_NAME", args.database)

    # Interactive password prompt if not provided
    if not args.password:
        import getpass
        args.password = getpass.getpass(f"Enter password for {args.user}: ")

    setup = DatabaseSetup(
        host=args.host,
        port=args.port,
        user=args.user,
        password=args.password,
        database=args.database,
    )

    setup.run_setup()
    
    if not args.skip_sample_data:
        pass  # Already loaded in run_setup
    else:
        logger.info("Skipped sample data loading (use --skip-sample-data to omit)")


if __name__ == "__main__":
    main()
