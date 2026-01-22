-- CoastalPulse AI & Forecasting Schema
-- Additional tables for storing forecasts, anomalies, and AI-generated insights

-- ============================================================================
-- Forecasts Table
-- ============================================================================

CREATE TABLE IF NOT EXISTS analytics.forecasts (
    id BIGSERIAL PRIMARY KEY,
    village VARCHAR(100) NOT NULL,
    species VARCHAR(100) NOT NULL,
    forecast_date DATE NOT NULL,
    predicted_catch_kg NUMERIC(10, 2) NOT NULL,
    lower_bound NUMERIC(10, 2),
    upper_bound NUMERIC(10, 2),
    confidence NUMERIC(3, 2),  -- 0-1
    model_type VARCHAR(50),  -- linear_trend, sarima, prophet, ensemble
    trained_at TIMESTAMP DEFAULT NOW(),
    training_data_points INT,
    model_rmse NUMERIC(10, 4),
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_forecasts_village_date ON analytics.forecasts(village, forecast_date);
CREATE INDEX idx_forecasts_species_date ON analytics.forecasts(species, forecast_date);
CREATE INDEX idx_forecasts_confidence ON analytics.forecasts(confidence DESC);

-- ============================================================================
-- Anomalies Log Table
-- ============================================================================

CREATE TABLE IF NOT EXISTS analytics.anomalies (
    id BIGSERIAL PRIMARY KEY,
    anomaly_type VARCHAR(100) NOT NULL,  -- cpue_drop, effort_spike, catch_anomaly, etc
    village VARCHAR(100),
    species VARCHAR(100),
    severity VARCHAR(20) NOT NULL,  -- low, medium, high, critical
    detected_value NUMERIC(12, 4),
    expected_value NUMERIC(12, 4),
    deviation_pct NUMERIC(5, 2),
    threshold_pct NUMERIC(5, 2),
    related_record_id BIGINT,  -- Reference to raw table
    detected_at TIMESTAMP NOT NULL DEFAULT NOW(),
    reviewed_at TIMESTAMP,
    reviewed_by VARCHAR(100),
    review_notes TEXT,
    resolution_status VARCHAR(50),  -- unreviewed, false_positive, confirmed, resolved
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_anomalies_severity ON analytics.anomalies(severity);
CREATE INDEX idx_anomalies_village_detected ON analytics.anomalies(village, detected_at DESC);
CREATE INDEX idx_anomalies_status ON analytics.anomalies(resolution_status);
CREATE INDEX idx_anomalies_type_date ON analytics.anomalies(anomaly_type, detected_at DESC);

-- ============================================================================
-- Insights Reports Table
-- ============================================================================

CREATE TABLE IF NOT EXISTS analytics.insights_reports (
    id BIGSERIAL PRIMARY KEY,
    report_date DATE NOT NULL,
    report_type VARCHAR(50),  -- weekly, monthly, custom
    generated_at TIMESTAMP DEFAULT NOW(),
    
    -- Summary metrics
    total_catch_kg NUMERIC(12, 2),
    total_effort_hours NUMERIC(12, 2),
    avg_cpue NUMERIC(10, 4),
    active_villages INT,
    species_count INT,
    
    -- Findings
    anomalies_detected INT,
    critical_anomalies INT,
    patterns_identified INT,
    forecasts_generated INT,
    
    -- Content
    narrative TEXT,  -- Generated text summary
    recommendations JSONB,  -- Array of recommendations
    insights JSONB,  -- Structured insights
    
    -- Metadata
    data_days_included INT,
    forecast_horizon_days INT,
    model_versions JSONB,
    
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_insights_reports_date ON analytics.insights_reports(report_date DESC);
CREATE INDEX idx_insights_reports_type ON analytics.insights_reports(report_type);

-- ============================================================================
-- Model Performance Tracking
-- ============================================================================

CREATE TABLE IF NOT EXISTS analytics.model_performance (
    id BIGSERIAL PRIMARY KEY,
    model_name VARCHAR(100) NOT NULL,  -- linear_trend, sarima, prophet
    model_version VARCHAR(50),
    training_date DATE,
    
    -- Metrics
    rmse NUMERIC(10, 4),  -- Root Mean Squared Error
    mae NUMERIC(10, 4),   -- Mean Absolute Error
    mape NUMERIC(5, 2),   -- Mean Absolute Percentage Error
    r_squared NUMERIC(5, 4),
    
    -- Data info
    training_data_points INT,
    test_data_points INT,
    prediction_horizon_days INT,
    
    -- Context
    villages_trained INT,
    species_trained INT,
    performance_as_of DATE,
    
    -- Notes
    notes TEXT,
    
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================================
-- Recommendation Queue
-- ============================================================================

CREATE TABLE IF NOT EXISTS analytics.recommendations_queue (
    id BIGSERIAL PRIMARY KEY,
    recommendation TEXT NOT NULL,
    priority VARCHAR(20) NOT NULL,  -- low, medium, high, critical
    category VARCHAR(50),  -- data_quality, management, forecast, anomaly
    
    -- Targeting
    village VARCHAR(100),
    species VARCHAR(100),
    
    -- Tracking
    created_at TIMESTAMP DEFAULT NOW(),
    assigned_to VARCHAR(100),
    status VARCHAR(50) DEFAULT 'pending',  -- pending, acknowledged, completed
    completed_at TIMESTAMP,
    feedback TEXT,
    
    -- Metadata
    source VARCHAR(100),  -- ai_engine, analyst, automated
    confidence NUMERIC(3, 2),
    
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_recommendations_queue_status ON analytics.recommendations_queue(status);
CREATE INDEX idx_recommendations_queue_priority ON analytics.recommendations_queue(priority);
CREATE INDEX idx_recommendations_queue_village ON analytics.recommendations_queue(village);

-- ============================================================================
-- Seasonal Patterns Table
-- ============================================================================

CREATE TABLE IF NOT EXISTS analytics.seasonal_patterns (
    id BIGSERIAL PRIMARY KEY,
    metric VARCHAR(100) NOT NULL,  -- catch_kg, effort_hours, cpue
    village VARCHAR(100),
    
    -- Pattern characteristics
    pattern_type VARCHAR(50),  -- increasing, decreasing, stable, cyclical
    peak_month INT,
    trough_month INT,
    amplitude NUMERIC(8, 4),
    confidence NUMERIC(3, 2),
    
    -- Statistical measures
    mean_value NUMERIC(12, 4),
    std_dev NUMERIC(12, 4),
    cv NUMERIC(5, 4),  -- Coefficient of variation
    
    -- Analysis period
    analysis_start_date DATE,
    analysis_end_date DATE,
    data_points_used INT,
    
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_seasonal_patterns_metric_village ON analytics.seasonal_patterns(metric, village);

-- ============================================================================
-- Data Quality Metrics Table
-- ============================================================================

CREATE TABLE IF NOT EXISTS analytics.data_quality_metrics (
    id BIGSERIAL PRIMARY KEY,
    measurement_date DATE NOT NULL,
    
    -- Completeness
    expected_submissions INT,
    actual_submissions INT,
    completeness_pct NUMERIC(5, 2),
    
    -- Validity
    valid_records INT,
    invalid_records INT,
    validity_pct NUMERIC(5, 2),
    
    -- Anomalies
    anomalies_detected INT,
    anomalies_resolved INT,
    
    -- Issues
    issues_found JSONB,  -- {type: count}
    
    created_at TIMESTAMP DEFAULT NOW()
);

-- ============================================================================
-- Views for Dashboard & API
-- ============================================================================

-- Recent anomalies with context
CREATE OR REPLACE VIEW analytics.recent_anomalies_view AS
SELECT 
    a.id,
    a.anomaly_type,
    a.village,
    a.species,
    a.severity,
    a.detected_value,
    a.expected_value,
    a.deviation_pct,
    a.detected_at,
    a.resolution_status,
    COALESCE(a.review_notes, '') as details
FROM analytics.anomalies a
WHERE a.detected_at >= NOW() - INTERVAL '30 days'
ORDER BY a.severity DESC, a.detected_at DESC;

-- Next week forecast summary
CREATE OR REPLACE VIEW analytics.forecast_summary_view AS
SELECT 
    f.village,
    f.species,
    f.forecast_date,
    f.predicted_catch_kg,
    f.confidence,
    f.model_type,
    LAG(f.predicted_catch_kg) OVER (PARTITION BY f.village, f.species ORDER BY f.forecast_date) as prev_day_forecast
FROM analytics.forecasts f
WHERE f.forecast_date >= CURRENT_DATE
  AND f.forecast_date <= CURRENT_DATE + INTERVAL '7 days'
ORDER BY f.forecast_date, f.village, f.species;

-- Village-level KPI trend
CREATE OR REPLACE VIEW analytics.village_trend_view AS
SELECT 
    v.village,
    v.metric_date,
    SUM(CASE WHEN v.metric = 'catch' THEN v.value ELSE 0 END) as total_catch_kg,
    SUM(CASE WHEN v.metric = 'effort' THEN v.value ELSE 0 END) as total_effort_hours,
    AVG(CASE WHEN v.metric = 'cpue' THEN v.value ELSE 0 END) as avg_cpue
FROM (
    SELECT 
        village,
        submission_date as metric_date,
        'catch' as metric,
        catch_kg as value
    FROM analytics.mart_kpis_daily
    UNION ALL
    SELECT 
        village,
        submission_date,
        'effort',
        standardized_effort
    FROM analytics.mart_kpis_daily
    UNION ALL
    SELECT 
        village,
        submission_date,
        'cpue',
        catch_kg / nullif(standardized_effort, 0)
    FROM analytics.mart_kpis_daily
) v
GROUP BY v.village, v.metric_date
ORDER BY v.village, v.metric_date DESC;

-- ============================================================================
-- Permissions
-- ============================================================================

GRANT SELECT ON analytics.forecasts TO PUBLIC;
GRANT SELECT ON analytics.anomalies TO PUBLIC;
GRANT SELECT ON analytics.insights_reports TO PUBLIC;
GRANT SELECT ON analytics.recommendations_queue TO PUBLIC;
GRANT SELECT ON analytics.recent_anomalies_view TO PUBLIC;
GRANT SELECT ON analytics.forecast_summary_view TO PUBLIC;
GRANT SELECT ON analytics.village_trend_view TO PUBLIC;

-- ============================================================================
-- Log
-- ============================================================================

DO $$
BEGIN
  RAISE NOTICE 'AI & Forecasting schema initialized at %', NOW();
END $$;
