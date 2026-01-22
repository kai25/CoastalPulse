"""
CoastalPulse AI Insights Engine
Advanced analytics: anomaly detection, forecasting, seasonal decomposition, catch prediction
"""

import logging
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
import json

try:
    from statsmodels.tsa.seasonal import seasonal_decompose
    from statsmodels.tsa.statespace.sarimax import SARIMAX
    import warnings
    warnings.filterwarnings('ignore')
except ImportError:
    pass

logger = logging.getLogger(__name__)

# ============================================================================
# Data Classes
# ============================================================================

@dataclass
class AnomalyAlert:
    """Detected anomaly with severity and context"""
    anomaly_type: str  # cpue_drop, effort_spike, catch_decline, etc.
    village: str
    species: str
    severity: str  # low, medium, high, critical
    detected_value: float
    expected_value: float
    threshold_pct: float
    timestamp: datetime
    recommendation: str

@dataclass
class SeasonalPattern:
    """Identified seasonal pattern"""
    metric: str  # catch, effort, cpue
    pattern: str  # increasing, decreasing, stable, cyclical
    peak_month: int
    trough_month: int
    amplitude: float  # Standard deviations from mean
    confidence: float  # 0-1

@dataclass
class CatchForecast:
    """Predicted catch values"""
    village: str
    species: str
    forecast_date: datetime
    predicted_catch_kg: float
    lower_bound: float
    upper_bound: float
    confidence: float  # 0-1
    model_type: str  # prophet, sarima, ensemble


# ============================================================================
# Anomaly Detection Engine
# ============================================================================

class AnomalyDetector:
    """Detect anomalies in catch and effort data"""
    
    def __init__(self, z_score_threshold: float = 2.5):
        self.z_score_threshold = z_score_threshold
        self.anomalies: List[AnomalyAlert] = []
    
    def detect_cpue_drops(
        self,
        df: pd.DataFrame,
        window_days: int = 7,
        drop_threshold: float = 0.15,
    ) -> List[AnomalyAlert]:
        """
        Detect sudden CPUE drops.
        
        Args:
            df: DataFrame with submission_date, village, species, cpue columns
            window_days: Rolling window for comparison
            drop_threshold: Alert if drop > 15% WoW
        
        Returns:
            List of anomaly alerts
        """
        logger.info(f"Detecting CPUE drops (threshold: {drop_threshold:.0%})...")
        
        alerts = []
        
        # Group by village and species
        for (village, species), group in df.groupby(['village', 'species']):
            group = group.sort_values('submission_date')
            
            # Calculate rolling CPUE
            group['cpue_rolling'] = group['cpue'].rolling(window=window_days, min_periods=1).mean()
            group['cpue_shift'] = group['cpue_rolling'].shift(1)
            group['cpue_change_pct'] = (group['cpue_rolling'] - group['cpue_shift']) / group['cpue_shift']
            
            # Find drops
            drops = group[group['cpue_change_pct'] < -drop_threshold]
            
            for _, row in drops.iterrows():
                severity = "critical" if row['cpue_change_pct'] < -0.25 else "high"
                
                alert = AnomalyAlert(
                    anomaly_type="cpue_drop",
                    village=village,
                    species=species,
                    severity=severity,
                    detected_value=row['cpue'],
                    expected_value=row['cpue_shift'],
                    threshold_pct=drop_threshold,
                    timestamp=row['submission_date'],
                    recommendation=f"Follow up on CPUE decline in {village} ({species}). "
                                   f"Possible causes: reduced effort, seasonal shift, stock depletion.",
                )
                alerts.append(alert)
                logger.warning(f"  ⚠️  {village} {species}: CPUE dropped {row['cpue_change_pct']:.1%}")
        
        self.anomalies.extend(alerts)
        return alerts
    
    def detect_effort_spikes(
        self,
        df: pd.DataFrame,
        spike_threshold: float = 2.0,
    ) -> List[AnomalyAlert]:
        """
        Detect unusual effort spikes (fishing pressure changes).
        
        Args:
            df: DataFrame with submission_date, village, standardized_effort columns
            spike_threshold: Alert if effort > 2 std devs above mean
        
        Returns:
            List of anomaly alerts
        """
        logger.info(f"Detecting effort spikes (threshold: {spike_threshold:.1f} std devs)...")
        
        alerts = []
        
        for village, group in df.groupby('village'):
            # Calculate z-scores
            mean_effort = group['standardized_effort'].mean()
            std_effort = group['standardized_effort'].std()
            group['effort_zscore'] = (group['standardized_effort'] - mean_effort) / std_effort
            
            # Find spikes
            spikes = group[group['effort_zscore'] > spike_threshold]
            
            for _, row in spikes.iterrows():
                pct_above_mean = ((row['standardized_effort'] - mean_effort) / mean_effort) * 100
                
                alert = AnomalyAlert(
                    anomaly_type="effort_spike",
                    village=village,
                    species="All",
                    severity="medium" if pct_above_mean < 50 else "high",
                    detected_value=row['standardized_effort'],
                    expected_value=mean_effort,
                    threshold_pct=pct_above_mean / 100,
                    timestamp=row['submission_date'],
                    recommendation=f"Unusual fishing activity in {village}. "
                                   f"Verify data quality and check for seasonal events.",
                )
                alerts.append(alert)
                logger.warning(f"  ⚠️  {village}: Effort spike {pct_above_mean:.0f}% above average")
        
        self.anomalies.extend(alerts)
        return alerts
    
    def detect_catch_anomalies(
        self,
        df: pd.DataFrame,
        z_threshold: float = None,
    ) -> List[AnomalyAlert]:
        """
        Detect unusual catch events (zero catches, extreme values).
        
        Args:
            df: DataFrame with catch_kg, village, species columns
            z_threshold: Z-score threshold (default: self.z_score_threshold)
        
        Returns:
            List of anomaly alerts
        """
        logger.info(f"Detecting catch anomalies...")
        
        z_threshold = z_threshold or self.z_score_threshold
        alerts = []
        
        for (village, species), group in df.groupby(['village', 'species']):
            mean_catch = group['catch_kg'].mean()
            std_catch = group['catch_kg'].std()
            
            if std_catch == 0:
                continue
            
            # Z-scores
            z_scores = np.abs((group['catch_kg'] - mean_catch) / std_catch)
            anomalies = group[z_scores > z_threshold]
            
            for _, row in anomalies.iterrows():
                deviation_pct = ((row['catch_kg'] - mean_catch) / mean_catch) * 100
                severity = "high" if abs(deviation_pct) > 100 else "medium"
                
                alert = AnomalyAlert(
                    anomaly_type="catch_anomaly",
                    village=village,
                    species=species,
                    severity=severity,
                    detected_value=row['catch_kg'],
                    expected_value=mean_catch,
                    threshold_pct=z_threshold * (std_catch / mean_catch) if mean_catch > 0 else 0,
                    timestamp=row['submission_date'],
                    recommendation=f"Verify catch record for {village} {species}. "
                                   f"Value {deviation_pct:.0f}% above typical range.",
                )
                alerts.append(alert)
        
        self.anomalies.extend(alerts)
        return alerts


# ============================================================================
# Seasonal Decomposition
# ============================================================================

class SeasonalAnalyzer:
    """Analyze seasonal patterns in catch and effort"""
    
    def decompose_time_series(
        self,
        df: pd.DataFrame,
        metric_col: str = "catch_kg",
        period: int = 30,
        min_periods: int = 90,
    ) -> Optional[Dict]:
        """
        Decompose time series into trend, seasonal, residual components.
        
        Args:
            df: Daily aggregated data with submission_date index
            metric_col: Column to decompose (catch_kg, effort_hours, cpue)
            period: Seasonal period (days)
            min_periods: Minimum data points for decomposition
        
        Returns:
            {trend, seasonal, residual} arrays or None if insufficient data
        """
        logger.info(f"Decomposing {metric_col} (period={period} days)...")
        
        if len(df) < min_periods:
            logger.warning(f"Insufficient data: {len(df)} < {min_periods}")
            return None
        
        try:
            # Ensure daily frequency
            daily = df.resample('D')[metric_col].mean()
            
            # Decompose
            decomposition = seasonal_decompose(daily, model='additive', period=period)
            
            return {
                "trend": decomposition.trend.values,
                "seasonal": decomposition.seasonal.values,
                "residual": decomposition.resid.values,
                "dates": daily.index.tolist(),
            }
        except Exception as e:
            logger.error(f"Decomposition failed: {e}")
            return None
    
    def detect_patterns(
        self,
        df: pd.DataFrame,
        metric_col: str = "catch_kg",
    ) -> List[SeasonalPattern]:
        """
        Identify seasonal patterns (peak months, trends).
        
        Args:
            df: Monthly aggregated data with month column
            metric_col: Metric to analyze
        
        Returns:
            List of identified patterns
        """
        logger.info(f"Detecting seasonal patterns in {metric_col}...")
        
        patterns = []
        
        # Group by month
        if 'month' not in df.columns:
            df['month'] = df.index.month
        
        monthly_stats = df.groupby('month')[metric_col].agg(['mean', 'std', 'count'])
        
        # Find peak and trough
        peak_month = monthly_stats['mean'].idxmax()
        trough_month = monthly_stats['mean'].idxmin()
        
        peak_value = monthly_stats.loc[peak_month, 'mean']
        trough_value = monthly_stats.loc[trough_month, 'mean']
        overall_mean = monthly_stats['mean'].mean()
        overall_std = monthly_stats['mean'].std()
        
        amplitude = (peak_value - trough_value) / (2 * overall_std) if overall_std > 0 else 0
        
        # Determine pattern type
        if amplitude < 0.5:
            pattern_type = "stable"
            confidence = 0.6
        elif peak_month < 6:
            pattern_type = "increasing"
            confidence = 0.7
        elif peak_month > 6:
            pattern_type = "decreasing"
            confidence = 0.7
        else:
            pattern_type = "cyclical"
            confidence = 0.8
        
        seasonal_pattern = SeasonalPattern(
            metric=metric_col,
            pattern=pattern_type,
            peak_month=peak_month,
            trough_month=trough_month,
            amplitude=amplitude,
            confidence=confidence,
        )
        
        patterns.append(seasonal_pattern)
        logger.info(f"  ✓ Pattern: {pattern_type} (peak: month {peak_month}, trough: month {trough_month})")
        
        return patterns


# ============================================================================
# Catch Forecasting
# ============================================================================

class CatchForecaster:
    """Predict future catch using multiple models"""
    
    def __init__(self):
        self.models = {}
        self.forecasts: List[CatchForecast] = []
    
    def forecast_simple_trend(
        self,
        df: pd.DataFrame,
        village: str,
        species: str,
        days_ahead: int = 7,
    ) -> List[CatchForecast]:
        """
        Simple trend-based forecast using linear regression.
        
        Args:
            df: Historical daily catch data
            village: Target village
            species: Target species
            days_ahead: Forecast horizon
        
        Returns:
            List of forecasts
        """
        logger.info(f"Forecasting {village} {species} ({days_ahead} days ahead)...")
        
        forecasts = []
        
        try:
            # Filter data
            data = df[(df['village'] == village) & (df['species'] == species)].copy()
            
            if len(data) < 10:
                logger.warning(f"  Insufficient history for {village}/{species}")
                return forecasts
            
            data = data.sort_values('submission_date')
            data['days_since_start'] = (data['submission_date'] - data['submission_date'].min()).dt.days
            
            # Fit trend
            z = np.polyfit(data['days_since_start'], data['catch_kg'], 1)
            p = np.poly1d(z)
            
            # Calculate RMSE for confidence
            predictions = p(data['days_since_start'])
            rmse = np.sqrt(np.mean((predictions - data['catch_kg']) ** 2))
            std_catch = data['catch_kg'].std()
            
            confidence = max(0.0, min(1.0, 1.0 - (rmse / std_catch)))
            
            # Generate forecasts
            last_day = data['days_since_start'].max()
            for i in range(1, days_ahead + 1):
                future_day = last_day + i
                predicted = p(future_day)
                
                # Confidence intervals
                lower = predicted - rmse
                upper = predicted + rmse
                
                forecast = CatchForecast(
                    village=village,
                    species=species,
                    forecast_date=data['submission_date'].max() + timedelta(days=i),
                    predicted_catch_kg=max(0, predicted),
                    lower_bound=max(0, lower),
                    upper_bound=upper,
                    confidence=confidence,
                    model_type="linear_trend",
                )
                forecasts.append(forecast)
            
            self.forecasts.extend(forecasts)
            logger.info(f"  ✓ Forecasted {len(forecasts)} days")
        
        except Exception as e:
            logger.error(f"Forecast failed for {village}/{species}: {e}")
        
        return forecasts
    
    def forecast_ensemble(
        self,
        df: pd.DataFrame,
        village: str,
        species: str,
        days_ahead: int = 7,
    ) -> List[CatchForecast]:
        """
        Ensemble forecast combining multiple models.
        
        Args:
            df: Historical data
            village: Target village
            species: Target species
            days_ahead: Forecast horizon
        
        Returns:
            Ensemble forecasts
        """
        logger.info(f"Ensemble forecasting {village}/{species}...")
        
        # For now, use simple trend as base
        # TODO: Add Prophet, SARIMA, other models
        
        return self.forecast_simple_trend(df, village, species, days_ahead)


# ============================================================================
# AI Insights Generator (Main Engine)
# ============================================================================

class AIInsightsEngine:
    """Main orchestrator for AI-powered insights"""
    
    def __init__(self, openai_api_key: str = None):
        self.openai_api_key = openai_api_key
        self.anomaly_detector = AnomalyDetector()
        self.seasonal_analyzer = SeasonalAnalyzer()
        self.catch_forecaster = CatchForecaster()
        self.insights = {}
    
    def generate_insights(
        self,
        daily_df: pd.DataFrame,
        monthly_df: pd.DataFrame = None,
    ) -> Dict:
        """
        Generate comprehensive insights from data.
        
        Args:
            daily_df: Daily catch/effort data
            monthly_df: Monthly aggregated data (optional)
        
        Returns:
            Dictionary with anomalies, patterns, forecasts, recommendations
        """
        logger.info("Generating AI insights...")
        
        results = {
            "generated_at": datetime.now().isoformat(),
            "anomalies": [],
            "patterns": [],
            "forecasts": [],
            "recommendations": [],
        }
        
        # Step 1: Detect anomalies
        logger.info("Step 1: Anomaly detection...")
        cpue_alerts = self.anomaly_detector.detect_cpue_drops(daily_df)
        effort_alerts = self.anomaly_detector.detect_effort_spikes(daily_df)
        catch_alerts = self.anomaly_detector.detect_catch_anomalies(daily_df)
        
        all_alerts = cpue_alerts + effort_alerts + catch_alerts
        results["anomalies"] = [
            {
                "type": a.anomaly_type,
                "village": a.village,
                "species": a.species,
                "severity": a.severity,
                "detected_value": float(a.detected_value),
                "expected_value": float(a.expected_value),
                "timestamp": a.timestamp.isoformat(),
                "recommendation": a.recommendation,
            }
            for a in all_alerts
        ]
        logger.info(f"  ✓ Found {len(all_alerts)} anomalies")
        
        # Step 2: Detect seasonal patterns
        if monthly_df is not None:
            logger.info("Step 2: Seasonal analysis...")
            patterns = self.seasonal_analyzer.detect_patterns(monthly_df)
            results["patterns"] = [
                {
                    "metric": p.metric,
                    "pattern": p.pattern,
                    "peak_month": int(p.peak_month),
                    "trough_month": int(p.trough_month),
                    "amplitude": float(p.amplitude),
                    "confidence": float(p.confidence),
                }
                for p in patterns
            ]
            logger.info(f"  ✓ Identified {len(patterns)} patterns")
        
        # Step 3: Generate forecasts
        logger.info("Step 3: Forecast generation...")
        villages = daily_df['village'].unique()
        species_list = daily_df['species'].unique()
        
        for village in villages[:3]:  # Limit to top 3 villages
            for species in species_list[:3]:  # Limit to top 3 species
                forecasts = self.catch_forecaster.forecast_simple_trend(daily_df, village, species)
                results["forecasts"].extend(
                    [
                        {
                            "village": f.village,
                            "species": f.species,
                            "forecast_date": f.forecast_date.isoformat(),
                            "predicted_catch_kg": float(f.predicted_catch_kg),
                            "lower_bound": float(f.lower_bound),
                            "upper_bound": float(f.upper_bound),
                            "confidence": float(f.confidence),
                            "model_type": f.model_type,
                        }
                        for f in forecasts
                    ]
                )
        logger.info(f"  ✓ Generated {len(results['forecasts'])} forecasts")
        
        # Step 4: Generate recommendations
        logger.info("Step 4: Recommendations...")
        results["recommendations"] = self._generate_recommendations(results)
        logger.info(f"  ✓ Generated {len(results['recommendations'])} recommendations")
        
        self.insights = results
        return results
    
    def _generate_recommendations(self, insights: Dict) -> List[str]:
        """Generate actionable recommendations from insights"""
        recommendations = []
        
        # High-severity anomalies
        high_severity = [a for a in insights["anomalies"] if a["severity"] in ["high", "critical"]]
        if high_severity:
            recommendations.append(
                f"⚠️  {len(high_severity)} high-severity anomalies detected. Requires immediate review."
            )
        
        # Declining patterns
        declining = [p for p in insights["patterns"] if p["pattern"] == "decreasing"]
        if declining:
            recommendations.append(
                "📉 Declining catch trends detected in some areas. Consider management intervention."
            )
        
        # Forecast insights
        low_confidence_forecasts = [f for f in insights["forecasts"] if f["confidence"] < 0.6]
        if low_confidence_forecasts:
            recommendations.append(
                f"📊 {len(low_confidence_forecasts)} forecasts have low confidence (< 60%). More data needed."
            )
        
        if not recommendations:
            recommendations.append("✓ All metrics within normal parameters. Continue monitoring.")
        
        return recommendations
    
    def generate_narrative(self) -> str:
        """Generate plain-language narrative from insights"""
        if not self.insights:
            return "No insights generated yet."
        
        narrative = "# Weekly CoastalPulse AI Insights\n\n"
        
        # Anomalies section
        if self.insights["anomalies"]:
            narrative += "## 🚨 Anomalies Detected\n\n"
            for a in self.insights["anomalies"][:3]:  # Top 3
                narrative += f"- **{a['village']} ({a['species']}): {a['type'].replace('_', ' ')}**\n"
                narrative += f"  Severity: {a['severity'].upper()}\n"
                narrative += f"  {a['recommendation']}\n\n"
        
        # Patterns section
        if self.insights["patterns"]:
            narrative += "## 📈 Seasonal Patterns\n\n"
            for p in self.insights["patterns"]:
                narrative += f"- **{p['metric'].upper()}**: {p['pattern']} pattern detected\n"
                narrative += f"  Peak: Month {p['peak_month']}, Trough: Month {p['trough_month']}\n\n"
        
        # Forecasts section
        if self.insights["forecasts"]:
            narrative += "## 🔮 7-Day Forecast\n\n"
            unique_locations = set((f["village"], f["species"]) for f in self.insights["forecasts"][:3])
            for village, species in unique_locations:
                forecasts = [f for f in self.insights["forecasts"] if f["village"] == village and f["species"] == species]
                avg_forecast = np.mean([f["predicted_catch_kg"] for f in forecasts])
                narrative += f"- **{village} ({species})**: Avg {avg_forecast:.1f} kg expected\n"
        
        # Recommendations section
        narrative += "## 💡 Recommendations\n\n"
        for rec in self.insights["recommendations"]:
            narrative += f"- {rec}\n"
        
        return narrative


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    logger.info("CoastalPulse AI Insights Engine loaded")
