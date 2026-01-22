"""
CoastalPulse Interactive Dashboard
Real-time visualization of catch data, forecasts, and anomalies
Built with Streamlit for rapid prototyping and deployment
"""

import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, timedelta
import psycopg2
from psycopg2.extras import RealDictCursor
import os
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ============================================================================
# Page Configuration
# ============================================================================

st.set_page_config(
    page_title="CoastalPulse Dashboard",
    page_icon="🐠",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ============================================================================
# Database Connection
# ============================================================================

@st.cache_resource
def get_db_connection():
    """Get PostgreSQL connection with caching"""
    try:
        conn = psycopg2.connect(
            host=os.getenv("DB_HOST", "localhost"),
            user=os.getenv("DB_USER", "coastalpulse_admin"),
            password=os.getenv("DB_PASSWORD", ""),
            database=os.getenv("DB_NAME", "coastalpulse"),
        )
        return conn
    except Exception as e:
        st.error(f"Database connection failed: {e}")
        return None

@st.cache_data(ttl=300)  # Cache for 5 minutes
def fetch_catch_data(days_back=30):
    """Fetch catch data from database"""
    conn = get_db_connection()
    if not conn:
        return pd.DataFrame()
    
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            sql = """
                SELECT 
                    submission_date,
                    village,
                    species,
                    catch_kg,
                    standardized_effort,
                    catch_kg / nullif(standardized_effort, 0) as cpue
                FROM analytics.mart_cpue_daily
                WHERE submission_date >= NOW() - interval '%s days'
                ORDER BY submission_date DESC
            """
            cur.execute(sql, [days_back])
            rows = cur.fetchall()
            return pd.DataFrame([dict(row) for row in rows])
    finally:
        conn.close()

@st.cache_data(ttl=300)
def fetch_forecasts(days_ahead=7):
    """Fetch forecasts from database"""
    conn = get_db_connection()
    if not conn:
        return pd.DataFrame()
    
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            sql = """
                SELECT 
                    forecast_date,
                    village,
                    species,
                    predicted_catch_kg,
                    lower_bound,
                    upper_bound,
                    confidence
                FROM analytics.forecasts
                WHERE forecast_date >= NOW()
                  AND forecast_date <= NOW() + interval '%s days'
                ORDER BY forecast_date
            """
            cur.execute(sql, [days_ahead])
            rows = cur.fetchall()
            return pd.DataFrame([dict(row) for row in rows])
    finally:
        conn.close()

@st.cache_data(ttl=300)
def fetch_anomalies(days_back=7):
    """Fetch recent anomalies"""
    conn = get_db_connection()
    if not conn:
        return pd.DataFrame()
    
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            sql = """
                SELECT 
                    changed_at as timestamp,
                    jsonb_extract_text(new_values, 'anomaly_type') as type,
                    jsonb_extract_text(new_values, 'village') as village,
                    jsonb_extract_text(new_values, 'species') as species,
                    jsonb_extract_text(new_values, 'severity') as severity,
                    jsonb_extract_text(new_values, 'recommendation') as recommendation
                FROM audit.audit_log
                WHERE changed_at >= NOW() - interval '%s days'
                  AND new_values->>'anomaly_type' IS NOT NULL
                ORDER BY changed_at DESC
                LIMIT 50
            """
            cur.execute(sql, [days_back])
            rows = cur.fetchall()
            return pd.DataFrame([dict(row) for row in rows])
    finally:
        conn.close()

# ============================================================================
# Dashboard Header
# ============================================================================

col1, col2, col3 = st.columns([1, 2, 1])

with col1:
    st.image("https://via.placeholder.com/100", width=100)

with col2:
    st.title("🌊 CoastalPulse Dashboard")
    st.markdown("*Real-time coastal fisheries intelligence*")

with col3:
    refresh_btn = st.button("🔄 Refresh Data", use_container_width=True)
    if refresh_btn:
        st.cache_data.clear()
        st.rerun()

st.divider()

# ============================================================================
# Sidebar Filters
# ============================================================================

st.sidebar.header("⚙️ Filters & Settings")

days_back = st.sidebar.slider("Historical Data (days)", 7, 90, 30)
days_forecast = st.sidebar.slider("Forecast Horizon (days)", 1, 30, 7)

selected_villages = st.sidebar.multiselect(
    "Villages",
    ["All", "Village A", "Village B", "Village C", "Village D", "Village E"],
    default=["All"]
)

selected_species = st.sidebar.multiselect(
    "Species",
    ["All", "Trevally", "Grouper", "Mackerel", "Snapper", "Tuna"],
    default=["All"]
)

st.sidebar.divider()
st.sidebar.markdown("### 📊 Summary Stats")

# Fetch data
catch_df = fetch_catch_data(days_back)

if not catch_df.empty:
    total_catch = catch_df['catch_kg'].sum()
    avg_cpue = catch_df['cpue'].mean()
    active_villages = catch_df['village'].nunique()
    
    st.sidebar.metric("Total Catch (30d)", f"{total_catch:.0f} kg")
    st.sidebar.metric("Avg CPUE", f"{avg_cpue:.2f} kg/hr")
    st.sidebar.metric("Active Villages", active_villages)

# ============================================================================
# Main Content - Tabs
# ============================================================================

tab1, tab2, tab3, tab4 = st.tabs(["📊 Overview", "🔮 Forecasts", "⚠️ Anomalies", "📈 Analysis"])

# ============================================================================
# TAB 1: Overview
# ============================================================================

with tab1:
    st.header("Real-Time Overview")
    
    if not catch_df.empty:
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric(
                "Total Catch (30d)",
                f"{catch_df['catch_kg'].sum():.0f} kg",
                delta=f"{(catch_df['catch_kg'].sum() / catch_df['catch_kg'].sum() * 100):.1f}%"
            )
        
        with col2:
            st.metric(
                "Avg CPUE",
                f"{catch_df['cpue'].mean():.2f} kg/hr",
                delta=f"{(catch_df['cpue'].mean() / 3.5 - 1) * 100:.1f}%"
            )
        
        with col3:
            st.metric(
                "Active Villages",
                catch_df['village'].nunique(),
                delta=f"+{catch_df['village'].nunique() - 4}"
            )
        
        with col4:
            st.metric(
                "Species Caught",
                catch_df['species'].nunique(),
                delta="stable"
            )
        
        st.divider()
        
        # Time series chart
        st.subheader("Daily Catch Trend")
        
        daily_catch = catch_df.groupby('submission_date')['catch_kg'].sum().reset_index()
        
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=daily_catch['submission_date'],
            y=daily_catch['catch_kg'],
            mode='lines+markers',
            name='Daily Catch',
            line=dict(color='#1f77b4', width=2),
        ))
        
        fig.update_layout(
            title="Daily Catch (kg)",
            xaxis_title="Date",
            yaxis_title="Catch (kg)",
            hovermode='x unified',
            height=400,
        )
        
        st.plotly_chart(fig, use_container_width=True)
        
        # Village comparison
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("Catch by Village")
            village_catch = catch_df.groupby('village')['catch_kg'].sum().sort_values(ascending=False)
            fig = px.bar(
                x=village_catch.values,
                y=village_catch.index,
                orientation='h',
                title="Total Catch by Village",
                labels={'x': 'Catch (kg)', 'y': 'Village'},
            )
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            st.subheader("Catch by Species")
            species_catch = catch_df.groupby('species')['catch_kg'].sum().sort_values(ascending=False)
            fig = px.pie(
                values=species_catch.values,
                names=species_catch.index,
                title="Species Distribution",
            )
            st.plotly_chart(fig, use_container_width=True)

# ============================================================================
# TAB 2: Forecasts
# ============================================================================

with tab2:
    st.header("🔮 7-Day Catch Forecast")
    
    forecasts_df = fetch_forecasts(days_forecast)
    
    if not forecasts_df.empty:
        st.subheader("Forecast by Village & Species")
        
        # Create forecast visualization
        fig = go.Figure()
        
        for (village, species), group in forecasts_df.groupby(['village', 'species']):
            group = group.sort_values('forecast_date')
            
            fig.add_trace(go.Scatter(
                x=group['forecast_date'],
                y=group['predicted_catch_kg'],
                mode='lines+markers',
                name=f"{village} ({species})",
            ))
            
            # Add confidence interval
            fig.add_trace(go.Scatter(
                x=group['forecast_date'].tolist() + group['forecast_date'].tolist()[::-1],
                y=group['upper_bound'].tolist() + group['lower_bound'].tolist()[::-1],
                fill='toself',
                name=f"{village} CI",
                showlegend=False,
                opacity=0.2,
            ))
        
        fig.update_layout(
            title="Predicted Catch (kg) with 95% Confidence Intervals",
            xaxis_title="Date",
            yaxis_title="Catch (kg)",
            height=500,
            hovermode='x unified',
        )
        
        st.plotly_chart(fig, use_container_width=True)
        
        # Table view
        st.subheader("Forecast Details")
        forecast_table = forecasts_df.copy()
        forecast_table['predicted_catch_kg'] = forecast_table['predicted_catch_kg'].round(2)
        forecast_table['confidence'] = (forecast_table['confidence'] * 100).round(0).astype(int)
        st.dataframe(forecast_table, use_container_width=True, hide_index=True)
    else:
        st.info("No forecasts available yet. Come back later!")

# ============================================================================
# TAB 3: Anomalies
# ============================================================================

with tab3:
    st.header("⚠️ Anomalies & Alerts")
    
    anomalies_df = fetch_anomalies(days_back)
    
    if not anomalies_df.empty:
        # Summary cards
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            critical_count = len(anomalies_df[anomalies_df['severity'] == 'critical'])
            st.metric("Critical", critical_count, delta=None)
        
        with col2:
            high_count = len(anomalies_df[anomalies_df['severity'] == 'high'])
            st.metric("High", high_count, delta=None)
        
        with col3:
            medium_count = len(anomalies_df[anomalies_df['severity'] == 'medium'])
            st.metric("Medium", medium_count, delta=None)
        
        with col4:
            low_count = len(anomalies_df[anomalies_df['severity'] == 'low'])
            st.metric("Low", low_count, delta=None)
        
        st.divider()
        
        # Severity distribution
        severity_counts = anomalies_df['severity'].value_counts()
        fig = px.bar(
            x=severity_counts.index,
            y=severity_counts.values,
            title="Anomalies by Severity",
            labels={'x': 'Severity', 'y': 'Count'},
            color=severity_counts.index,
            color_discrete_map={
                'critical': '#d62728',
                'high': '#ff7f0e',
                'medium': '#ffbb78',
                'low': '#2ca02c'
            }
        )
        st.plotly_chart(fig, use_container_width=True)
        
        st.subheader("Recent Anomalies")
        
        # Color-coded anomaly list
        for _, anomaly in anomalies_df.head(20).iterrows():
            severity_color = {
                'critical': '🔴',
                'high': '🟠',
                'medium': '🟡',
                'low': '🟢'
            }.get(anomaly['severity'], '⚪')
            
            with st.expander(
                f"{severity_color} {anomaly['type'].replace('_', ' ').title()} - "
                f"{anomaly['village']} ({anomaly['species']})"
            ):
                st.markdown(f"**Severity**: {anomaly['severity'].upper()}")
                st.markdown(f"**When**: {anomaly['timestamp']}")
                st.markdown(f"**Recommendation**: {anomaly['recommendation']}")
    else:
        st.success("✓ No anomalies detected. All metrics within normal parameters.")

# ============================================================================
# TAB 4: Analysis
# ============================================================================

with tab4:
    st.header("📈 Advanced Analysis")
    
    if not catch_df.empty:
        st.subheader("CPUE Trends")
        
        # Calculate weekly CPUE
        catch_df['week'] = pd.to_datetime(catch_df['submission_date']).dt.to_period('W')
        weekly_cpue = catch_df.groupby('week')['cpue'].mean()
        
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=weekly_cpue.index.astype(str),
            y=weekly_cpue.values,
            mode='lines+markers',
            name='Weekly CPUE',
            line=dict(color='#2ca02c', width=2),
        ))
        
        fig.update_layout(
            title="Weekly Average CPUE (kg/hour)",
            xaxis_title="Week",
            yaxis_title="CPUE (kg/hr)",
            height=400,
        )
        
        st.plotly_chart(fig, use_container_width=True)
        
        # Effort analysis
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("Effort Distribution")
            effort_stats = catch_df.groupby('village')['standardized_effort'].sum().sort_values(ascending=False)
            fig = px.bar(
                x=effort_stats.values,
                y=effort_stats.index,
                orientation='h',
                title="Total Effort by Village (fisher-hours)",
            )
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            st.subheader("Effort vs Catch Correlation")
            
            corr_data = catch_df.groupby('village').agg({
                'standardized_effort': 'sum',
                'catch_kg': 'sum'
            }).reset_index()
            
            fig = px.scatter(
                corr_data,
                x='standardized_effort',
                y='catch_kg',
                text='village',
                title="Effort vs Catch (by Village)",
                labels={'standardized_effort': 'Effort (fisher-hours)', 'catch_kg': 'Catch (kg)'},
            )
            fig.update_traces(textposition='top center')
            st.plotly_chart(fig, use_container_width=True)

# ============================================================================
# Footer
# ============================================================================

st.divider()

col1, col2, col3 = st.columns(3)

with col1:
    st.markdown("**Last Updated**: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC"))

with col2:
    st.markdown("[📖 Documentation](https://github.com/kai25/CoastalPulse)")

with col3:
    st.markdown("[🐛 Report Issue](https://github.com/kai25/CoastalPulse/issues)")

st.markdown("---")
st.markdown(
    "*CoastalPulse: Trustworthy data for timely coastal fisheries decisions*"
)
