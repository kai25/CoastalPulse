#!/bin/bash
# Docker Compose Management for CoastalPulse Airflow

AIRFLOW_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

case "${1}" in
    start)
        echo "Starting CoastalPulse Airflow..."
        docker-compose -f "$AIRFLOW_DIR/docker-compose.yml" up -d
        echo "✓ Services started"
        echo "Airflow UI: http://localhost:8080"
        ;;
    
    stop)
        echo "Stopping CoastalPulse Airflow..."
        docker-compose -f "$AIRFLOW_DIR/docker-compose.yml" down
        echo "✓ Services stopped"
        ;;
    
    restart)
        echo "Restarting CoastalPulse Airflow..."
        docker-compose -f "$AIRFLOW_DIR/docker-compose.yml" restart
        echo "✓ Services restarted"
        ;;
    
    logs)
        SERVICE=${2:-airflow-scheduler}
        echo "Showing logs for $SERVICE..."
        docker-compose -f "$AIRFLOW_DIR/docker-compose.yml" logs -f "$SERVICE"
        ;;
    
    logs-all)
        echo "Showing all logs..."
        docker-compose -f "$AIRFLOW_DIR/docker-compose.yml" logs -f
        ;;
    
    status)
        echo "CoastalPulse Airflow Status:"
        docker-compose -f "$AIRFLOW_DIR/docker-compose.yml" ps
        ;;
    
    shell)
        SERVICE=${2:-airflow-webserver}
        echo "Opening shell in $SERVICE..."
        docker-compose -f "$AIRFLOW_DIR/docker-compose.yml" exec "$SERVICE" bash
        ;;
    
    dags-list)
        echo "Available DAGs:"
        docker-compose -f "$AIRFLOW_DIR/docker-compose.yml" exec -T airflow-webserver airflow dags list
        ;;
    
    tasks-list)
        DAG=${2:-coastalpulse_daily_pipeline}
        echo "Tasks in $DAG:"
        docker-compose -f "$AIRFLOW_DIR/docker-compose.yml" exec -T airflow-webserver airflow tasks list "$DAG"
        ;;
    
    test-dag)
        DAG=${2:-coastalpulse_daily_pipeline}
        DATE=${3:-$(date +%Y-%m-%d)}
        echo "Testing $DAG on $DATE..."
        docker-compose -f "$AIRFLOW_DIR/docker-compose.yml" exec -T airflow-webserver airflow dags test "$DAG" "$DATE"
        ;;
    
    clean)
        echo "⚠️  WARNING: This will delete all Airflow data!"
        read -p "Continue? (y/N) " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            docker-compose -f "$AIRFLOW_DIR/docker-compose.yml" down -v
            rm -rf "$AIRFLOW_DIR/logs/*"
            echo "✓ Cleaned"
        fi
        ;;
    
    *)
        echo "CoastalPulse Airflow Management Script"
        echo "Usage: ./manage.sh COMMAND [args]"
        echo ""
        echo "Commands:"
        echo "  start              Start all services"
        echo "  stop               Stop all services"
        echo "  restart            Restart all services"
        echo "  status             Show service status"
        echo "  logs [service]     Show logs (default: airflow-scheduler)"
        echo "  logs-all           Show all logs"
        echo "  shell [service]    Open bash shell in service"
        echo "  dags-list          List available DAGs"
        echo "  tasks-list [dag]   List tasks in DAG"
        echo "  test-dag [dag]     Test DAG parsing"
        echo "  clean              Delete all data and logs"
        echo ""
        echo "Examples:"
        echo "  ./manage.sh start"
        echo "  ./manage.sh logs airflow-worker"
        echo "  ./manage.sh test-dag coastalpulse_daily_pipeline 2026-01-20"
        ;;
esac
