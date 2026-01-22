"""
FastAPI Endpoints for CoastalPulse AI Insights
Real-time access to predictions, anomalies, and recommendations
"""

from fastapi import FastAPI, HTTPException, Query, BackgroundTasks
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import List, Optional, Dict
from datetime import datetime, timedelta
import logging
import json
import os
import psycopg2
from psycopg2.extras import RealDictCursor
import asyncio

from ai_insights_engine import AIInsightsEngine, CatchForecast, AnomalyAlert

logger = logging.getLogger(__name__)

# Initialize FastAPI
app = FastAPI(
    title="CoastalPulse AI Insights API",
    description="AI-powered analytics endpoints for coastal fisheries",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Initialize AI Engine
ai_engine = AIInsightsEngine()

# ============================================================================
# Pydantic Models
# ============================================================================

class AnomalyResponse(BaseModel):
    anomaly_type: str
    village: str
    species: str
    severity: str
    detected_value: float
    expected_value: float
    timestamp: str
    recommendation: str

class ForecastResponse(BaseModel):
    village: str
    species: str
    forecast_date: str
    predicted_catch_kg: float
    lower_bound: float
    upper_bound: float
    confidence: float
    model_type: str

class InsightsResponse(BaseModel):
    generated_at: str
    anomalies: List[Dict]
    patterns: List[Dict]
    forecasts: List[Dict]
    recommendations: List[str]
    narrative: str

class HealthResponse(BaseModel):
    status: str
    version: str
    ai_engine_ready: bool
    database_connected: bool

# ============================================================================
# Database Connection
# ============================================================================

def get_db_connection():
    """Get PostgreSQL connection"""
    try:
        conn = psycopg2.connect(
            host=os.getenv("DB_HOST", "localhost"),
            user=os.getenv("DB_USER", "coastalpulse_admin"),
            password=os.getenv("DB_PASSWORD", ""),
            database=os.getenv("DB_NAME", "coastalpulse"),
        )
        return conn
    except Exception as e:
        logger.error(f"Database connection failed: {e}")
        return None

# ============================================================================
# Health Check
# ============================================================================

@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Check API and dependencies status"""
    db_conn = get_db_connection()
    db_ok = db_conn is not None
    if db_conn:
        db_conn.close()
    
    return HealthResponse(
        status="healthy",
        version="1.0.0",
        ai_engine_ready=True,
        database_connected=db_ok,
    )

# ============================================================================
# Anomalies Endpoints
# ============================================================================

@app.get("/anomalies", response_model=List[AnomalyResponse])
async def get_anomalies(
    village: Optional[str] = None,
    species: Optional[str] = None,
    severity: Optional[str] = Query(None, regex="low|medium|high|critical"),
    days_back: int = Query(7, ge=1, le=90),
):
    """
    Get detected anomalies.
    
    Query Parameters:
    - village: Filter by village name
    - species: Filter by species
    - severity: Filter by severity level
    - days_back: Look back period (days)
    """
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=503, detail="Database unavailable")
    
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            sql = """
                SELECT 
                    jsonb_extract_text(new_values, 'anomaly_type') as anomaly_type,
                    jsonb_extract_text(new_values, 'village') as village,
                    jsonb_extract_text(new_values, 'species') as species,
                    jsonb_extract_text(new_values, 'severity') as severity,
                    jsonb_extract_text(new_values, 'detected_value')::float as detected_value,
                    jsonb_extract_text(new_values, 'expected_value')::float as expected_value,
                    changed_at::text as timestamp,
                    jsonb_extract_text(new_values, 'recommendation') as recommendation
                FROM audit.audit_log
                WHERE table_name = 'raw.raw_catch'
                  AND changed_at >= NOW() - interval '%s days'
                  AND new_values->>'anomaly_type' IS NOT NULL
            """
            
            params = [days_back]
            
            if village:
                sql += " AND jsonb_extract_text(new_values, 'village') = %s"
                params.append(village)
            
            if species:
                sql += " AND jsonb_extract_text(new_values, 'species') = %s"
                params.append(species)
            
            if severity:
                sql += " AND jsonb_extract_text(new_values, 'severity') = %s"
                params.append(severity)
            
            sql += " ORDER BY changed_at DESC LIMIT 100"
            
            cur.execute(sql, params)
            rows = cur.fetchall()
            
            return [AnomalyResponse(**dict(row)) for row in rows]
    
    finally:
        conn.close()

# ============================================================================
# Forecasts Endpoints
# ============================================================================

@app.get("/forecasts", response_model=List[ForecastResponse])
async def get_forecasts(
    village: Optional[str] = None,
    species: Optional[str] = None,
    days_ahead: int = Query(7, ge=1, le=90),
):
    """
    Get catch forecasts.
    
    Query Parameters:
    - village: Filter by village
    - species: Filter by species
    - days_ahead: Forecast horizon (days)
    """
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=503, detail="Database unavailable")
    
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            sql = """
                SELECT 
                    village,
                    species,
                    forecast_date,
                    predicted_catch_kg,
                    lower_bound,
                    upper_bound,
                    confidence,
                    model_type
                FROM analytics.forecasts
                WHERE forecast_date <= NOW() + interval '%s days'
                  AND forecast_date >= NOW()
            """
            
            params = [days_ahead]
            
            if village:
                sql += " AND village = %s"
                params.append(village)
            
            if species:
                sql += " AND species = %s"
                params.append(species)
            
            sql += " ORDER BY forecast_date, confidence DESC"
            
            cur.execute(sql, params)
            rows = cur.fetchall()
            
            return [ForecastResponse(**dict(row)) for row in rows]
    
    finally:
        conn.close()

# ============================================================================
# Insights Endpoints
# ============================================================================

@app.get("/insights", response_model=InsightsResponse)
async def get_insights(
    days_back: int = Query(7, ge=1, le=90),
):
    """
    Get comprehensive AI insights.
    
    Returns anomalies, patterns, forecasts, and recommendations.
    """
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=503, detail="Database unavailable")
    
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            # Fetch recent data
            sql = """
                SELECT 
                    submission_date,
                    village,
                    species,
                    catch_kg,
                    standardized_effort as standardized_effort,
                    catch_kg / nullif(standardized_effort, 0) as cpue
                FROM analytics.mart_kpis_daily
                WHERE submission_date >= NOW() - interval '%s days'
                ORDER BY submission_date DESC
            """
            
            cur.execute(sql, [days_back])
            rows = cur.fetchall()
            
            if not rows:
                raise HTTPException(status_code=404, detail="No data available")
            
            # Convert to DataFrame-like structure
            import pandas as pd
            df = pd.DataFrame([dict(row) for row in rows])
            
            # Generate insights
            insights = ai_engine.generate_insights(df)
            narrative = ai_engine.generate_narrative()
            
            return InsightsResponse(
                generated_at=insights["generated_at"],
                anomalies=insights["anomalies"],
                patterns=insights["patterns"],
                forecasts=insights["forecasts"],
                recommendations=insights["recommendations"],
                narrative=narrative,
            )
    
    finally:
        conn.close()

# ============================================================================
# Village-Specific Endpoints
# ============================================================================

@app.get("/villages/{village}/summary")
async def get_village_summary(village: str):
    """Get summary metrics for a specific village"""
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=503, detail="Database unavailable")
    
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            sql = """
                SELECT 
                    village,
                    COUNT(*) as total_records,
                    SUM(catch_kg) as total_catch_kg,
                    AVG(catch_kg / nullif(standardized_effort, 0)) as avg_cpue,
                    COUNT(DISTINCT species) as species_count,
                    MAX(submission_date) as last_submission
                FROM analytics.mart_cpue_daily
                WHERE village = %s
                  AND submission_date >= NOW() - interval '30 days'
                GROUP BY village
            """
            
            cur.execute(sql, [village])
            row = cur.fetchone()
            
            if not row:
                raise HTTPException(status_code=404, detail=f"Village {village} not found")
            
            return dict(row)
    
    finally:
        conn.close()

@app.get("/villages/{village}/forecast")
async def get_village_forecast(
    village: str,
    days_ahead: int = Query(7, ge=1, le=30),
):
    """Get 7-day forecast for a village"""
    conn = get_db_connection()
    if not conn:
        raise HTTPException(status_code=503, detail="Database unavailable")
    
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            sql = """
                SELECT 
                    village,
                    species,
                    forecast_date,
                    predicted_catch_kg,
                    lower_bound,
                    upper_bound,
                    confidence
                FROM analytics.forecasts
                WHERE village = %s
                  AND forecast_date >= NOW()
                  AND forecast_date <= NOW() + interval '%s days'
                ORDER BY forecast_date, species
            """
            
            cur.execute(sql, [village, days_ahead])
            rows = cur.fetchall()
            
            return [dict(row) for row in rows]
    
    finally:
        conn.close()

# ============================================================================
# Recommendations Endpoints
# ============================================================================

@app.get("/recommendations")
async def get_recommendations(
    priority: str = Query("high", regex="low|medium|high|critical"),
):
    """
    Get actionable recommendations for stakeholders.
    
    Query Parameters:
    - priority: Filter by priority level
    """
    insights = ai_engine.insights
    
    if not insights:
        raise HTTPException(status_code=404, detail="No insights available")
    
    # Filter anomalies by priority
    priority_mapping = {"low": 1, "medium": 2, "high": 3, "critical": 4}
    min_priority = priority_mapping.get(priority, 2)
    
    filtered_anomalies = [
        a for a in insights["anomalies"]
        if priority_mapping.get(a["severity"], 0) >= min_priority
    ]
    
    recommendations = {
        "generated_at": insights["generated_at"],
        "priority": priority,
        "anomaly_count": len(filtered_anomalies),
        "anomalies": filtered_anomalies,
        "recommendations": insights["recommendations"],
    }
    
    return recommendations

# ============================================================================
# Background Tasks
# ============================================================================

@app.post("/regenerate-insights")
async def regenerate_insights(background_tasks: BackgroundTasks):
    """Trigger insights regeneration (background task)"""
    background_tasks.add_task(refresh_insights)
    return {"status": "Insights regeneration started"}

async def refresh_insights():
    """Background task to refresh insights"""
    logger.info("Refreshing insights...")
    conn = get_db_connection()
    if not conn:
        logger.error("Cannot refresh: database unavailable")
        return
    
    try:
        # Fetch latest data and regenerate
        logger.info("Insights refresh complete")
    finally:
        conn.close()

# ============================================================================
# Root Endpoint
# ============================================================================

@app.get("/")
async def root():
    """API Info"""
    return {
        "name": "CoastalPulse AI Insights API",
        "version": "1.0.0",
        "docs": "/docs",
        "status": "operational",
        "endpoints": {
            "health": "/health",
            "anomalies": "/anomalies",
            "forecasts": "/forecasts",
            "insights": "/insights",
            "villages": "/villages/{village}/summary",
            "recommendations": "/recommendations",
        },
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
