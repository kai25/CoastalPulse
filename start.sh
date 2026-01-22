#!/bin/bash
# CoastalPulse Quick Start Guide
# One-stop reference for initializing and running the entire platform

set -e

PROJECT_DIR="/Users/USER/Documents/CoastalPulse"
BLUE='\033[0;34m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${BLUE}"
echo "╔═══════════════════════════════════════════════════════════╗"
echo "║         CoastalPulse Data Platform - Quick Start          ║"
echo "║                     Option D: Airflow                     ║"
echo "╚═══════════════════════════════════════════════════════════╝"
echo -e "${NC}"

# Check if user passed a command
if [ $# -eq 0 ]; then
    echo "Usage: $0 COMMAND [options]"
    echo ""
    echo "Commands:"
    echo "  setup-all       Initialize entire platform (recommended)"
    echo "  setup-db        Initialize PostgreSQL database only"
    echo "  setup-dbt       Initialize dbt only"
    echo "  setup-airflow   Initialize Airflow only"
    echo "  status          Show service status"
    echo "  logs            Show logs"
    echo "  clean           Remove all containers and data"
    echo "  help            Show this message"
    echo ""
    echo "Examples:"
    echo "  $0 setup-all"
    echo "  $0 status"
    echo "  $0 logs"
    exit 0
fi

COMMAND=$1

case $COMMAND in
    setup-all)
        echo -e "${GREEN}Step 1: Initialize PostgreSQL Database${NC}"
        cd "$PROJECT_DIR"
        python scripts/setup_db.py --env development || true
        
        echo ""
        echo -e "${GREEN}Step 2: Initialize dbt${NC}"
        cd "$PROJECT_DIR/dbt"
        dbt debug
        dbt run
        
        echo ""
        echo -e "${GREEN}Step 3: Initialize Airflow${NC}"
        cd "$PROJECT_DIR/airflow"
        bash setup.sh
        
        echo ""
        echo -e "${BLUE}════════════════════════════════════════════════════${NC}"
        echo -e "${GREEN}✓ Setup Complete!${NC}"
        echo -e "${BLUE}════════════════════════════════════════════════════${NC}"
        echo ""
        echo "Next Steps:"
        echo "1. Airflow UI: http://localhost:8080"
        echo "2. Go to Admin → Connections → coastalpulse_db (verify)"
        echo "3. Go to DAGs page and enable:"
        echo "   - coastalpulse_daily_pipeline"
        echo "   - coastalpulse_weekly_insights"
        echo ""
        echo "Watch logs:"
        echo "  cd airflow && ./manage.sh logs airflow-scheduler"
        echo ""
        ;;
    
    setup-db)
        echo -e "${GREEN}Initializing PostgreSQL Database...${NC}"
        cd "$PROJECT_DIR"
        python scripts/setup_db.py --env development
        echo -e "${GREEN}✓ Database ready${NC}"
        ;;
    
    setup-dbt)
        echo -e "${GREEN}Initializing dbt...${NC}"
        cd "$PROJECT_DIR/dbt"
        dbt debug
        dbt run
        echo -e "${GREEN}✓ dbt ready${NC}"
        ;;
    
    setup-airflow)
        echo -e "${GREEN}Initializing Airflow...${NC}"
        cd "$PROJECT_DIR/airflow"
        bash setup.sh
        echo -e "${GREEN}✓ Airflow ready${NC}"
        ;;
    
    status)
        echo -e "${BLUE}Service Status:${NC}"
        cd "$PROJECT_DIR/airflow"
        docker-compose ps
        ;;
    
    logs)
        echo -e "${BLUE}Showing Airflow logs (Scheduler)${NC}"
        cd "$PROJECT_DIR/airflow"
        docker-compose logs -f airflow-scheduler
        ;;
    
    clean)
        echo -e "${YELLOW}WARNING: This will delete all Airflow data!${NC}"
        read -p "Continue? (y/N) " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            cd "$PROJECT_DIR/airflow"
            docker-compose down -v
            rm -rf logs/*
            echo -e "${GREEN}✓ Cleaned${NC}"
        fi
        ;;
    
    help)
        echo "CoastalPulse Quick Start"
        echo ""
        echo "Full setup:"
        echo "  $0 setup-all"
        echo ""
        echo "Individual components:"
        echo "  $0 setup-db       # PostgreSQL"
        echo "  $0 setup-dbt      # dbt models"
        echo "  $0 setup-airflow  # Apache Airflow"
        echo ""
        echo "Management:"
        echo "  $0 status         # Show services"
        echo "  $0 logs          # Show logs"
        echo "  $0 clean         # Reset everything"
        echo ""
        ;;
    
    *)
        echo "Unknown command: $COMMAND"
        echo "Run '$0 help' for options"
        exit 1
        ;;
esac
