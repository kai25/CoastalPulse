#!/bin/bash
# Airflow Quick Setup Script for CoastalPulse
# Run this to initialize Airflow in Docker

set -e

echo "🚀 CoastalPulse Airflow Setup"
echo "=============================="

AIRFLOW_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$AIRFLOW_DIR"

# Step 1: Check prerequisites
echo "✓ Checking Docker..."
docker --version > /dev/null || (echo "✗ Docker not installed" && exit 1)
docker-compose --version > /dev/null || (echo "✗ Docker Compose not installed" && exit 1)

# Step 2: Create .env from template
if [ ! -f ".env" ]; then
    echo "Creating .env from template..."
    cp .env.template .env
    echo "⚠️  Edit .env with your credentials before proceeding!"
    echo "Press Enter when ready..."
    read
fi

# Step 3: Start services
echo "Starting Docker services..."
docker-compose up -d postgres redis

echo "Waiting for PostgreSQL to be ready..."
sleep 10

# Step 4: Initialize Airflow DB
echo "Initializing Airflow database..."
docker-compose exec -T airflow-webserver airflow db init

# Step 5: Create admin user
echo "Creating Airflow admin user..."
docker-compose exec -T airflow-webserver airflow users create \
  --username admin \
  --password admin \
  --firstname Admin \
  --lastname User \
  --role Admin \
  --email admin@coastalpulse.local

# Step 6: Start remaining services
echo "Starting webserver, scheduler, and workers..."
docker-compose up -d airflow-webserver airflow-scheduler airflow-worker

# Step 7: Wait for webserver
echo "Waiting for webserver to be ready..."
for i in {1..30}; do
    if curl -s http://localhost:8080/health > /dev/null; then
        echo "✓ Webserver ready"
        break
    fi
    echo "Waiting... ($i/30)"
    sleep 2
done

# Step 8: Create database connection
echo "Creating coastalpulse_db connection in Airflow..."
docker-compose exec -T airflow-webserver airflow connections add \
  --conn-id coastalpulse_db \
  --conn-type postgres \
  --conn-host postgres \
  --conn-login coastalpulse_admin \
  --conn-password "$COASTALPULSE_DB_PASSWORD" \
  --conn-port 5432 \
  --conn-schema coastalpulse

# Step 9: Summary
echo ""
echo "✅ Setup Complete!"
echo "================================"
echo "Airflow UI: http://localhost:8080"
echo "Username: admin"
echo "Password: admin"
echo ""
echo "Next steps:"
echo "1. Login to Airflow UI"
echo "2. Go to Admin → Connections → coastalpulse_db to verify connection"
echo "3. Go to Admin → Variables to set thresholds"
echo "4. Enable DAGs on the DAGs page"
echo ""
echo "Helpful commands:"
echo "  docker-compose logs -f airflow-scheduler"
echo "  docker-compose logs -f airflow-worker"
echo "  docker-compose exec airflow-webserver airflow dags list"
echo "  docker-compose down"
echo ""
