# CoastalPulse

**Turning community fisheries data into real-time decisions.**

A Coastal Intelligence Platform for data-driven marine management. CoastalPulse enables coastal NGOs and community fisheries managers to transform scattered data into timely, auditable, actionable insights.

---

## 🎯 The Real Problem You're Solving

**Statement:** "Coastal NGOs and community fisheries managers collect a lot of data, but struggle to turn it into timely, trustworthy decisions."

### Pain Points (Real & Relatable)

- **Data scattered everywhere:** Excel files, KoboToolbox, WhatsApp photos, printed logs
- **No single source of truth:** Conflicting CPUE numbers, unclear effort metrics, closure tracking is manual
- **Weeks to insight:** Reports take forever → decisions are reactive, not proactive
- **No accountability:** Who edited what? When? Why? Silent overwrites cause trust issues
- **Feedback vacuum:** Data collectors never see how their data is used → poor data quality spirals
- **Governance blind spot:** No audit trail for compliance or stakeholder transparency

### Why This Matters to Recruiters

- Shows **domain understanding** beyond dashboards
- Demonstrates **stakeholder thinking** (not just technical specs)
- Proves **business impact** (faster decisions = better outcomes for communities)
- Signals you can architect for **data governance**, not just querying

---

## 🛠️ MVP Scope (Realistic But Impressive)

### Core Features

✅ **Ingest community fisheries + effort data**
   - Forms via KoboToolbox / Google Forms
   - Parse, validate, route to staging

✅ **Clean + standardize into analytics-ready tables**
   - Normalize species names (fuzzy matching where needed)
   - Standardize effort units (hours → standardized effort)
   - Handle outliers & data quality checks

✅ **Compute decision KPIs**
   - CPUE (catch per unit effort) by species, village, time period
   - Effort trends (fishing pressure over time)
   - Species composition shifts
   - Mean size / weight trends

✅ **Interactive dashboards for managers**
   - Real-time catch overview
   - Effort & CPUE trends
   - Species mix over time
   - Village-level performance

✅ **Monthly automated insight summaries**
   - Plain-language AI-generated summaries
   - Key changes flagged (>15% drops, emergencies)
   - Actionable recommendations

✅ **Role-based collaboration**
   - Viewer: see dashboards only
   - Editor: submit/edit data
   - Reviewer: approve submissions
   - Admin: manage users & settings

✅ **Data audit trail**
   - Track who edited what, when, why
   - Approval workflows (draft → reviewed → approved)
   - Prevent silent overwrites

**Think:** *"A smaller, smarter version of a government fisheries MIS, built for community fisheries."*

---

## 📊 Data Architecture (Interview Gold)

### Data Sources

- **Primary:** KoboToolbox / Google Forms (daily catch + effort submissions)/ Excel uploads
- **Optional:** Environmental data (sea surface temp CSV, tidal calendars)

### Data Pipeline (End-to-End)

```
KoboToolbox/Forms
        ↓
    Ingestion (Python)
        ↓
PostgreSQL (raw_* tables)
        ↓
dbt (transformations)
        ↓
Analytics tables (fact_* / dim_*)
        ↓
API (FastAPI) ← Dashboards, Insights
        ↓
Metabase/Power BI
```

### Core Tables (Schema)

**Raw Layer:**
- `raw_catch` — Daily catch submissions (species, weight, count, village, date)
- `raw_effort` — Effort data (boats, fisher count, hours, methods, date)

**Dimension Layer:**
- `dim_village` — Village metadata (coordinates, manager contact)
- `dim_species` — Species master (local name, scientific name, category)
- `dim_date` — Calendar table (for easier time-based queries)

**Fact Layer:**
- `fact_catch_effort` — Joined catch + effort by day/village/method
- `fact_kpis_daily` — Computed CPUE, effort, diversity metrics
- `audit_log` — Who edited what, when, approval status

**Summary Layer:**
- `Monthly_kpis` — Aggregated metrics ready for dashboards & insights

### dbt Transformations (Your Role)

- Standardize effort units (canoes × hours → standardized effort)
- Normalize species names (fuzzy match + manual lookup)
- Create reusable metrics:
  - CPUE = kg / standardized_effort
  - Effort trend = weekly_sum(effort)
  - Species diversity = shannon_entropy(species_catch)
- Compute weekly summaries
- Flag anomalies (>15% change, missing data, outliers)

**Why this matters:** This directly aligns with **Analytics Engineer** / **Data Analyst** roles. You're not just reporting—you're building reusable, tested transformations.

---

## 🔒 Technically Difficult Features (Standout Moments)

### A) Data Collaboration & Audit Trail

**What it does:**
- Tracks every edit (who, when, what changed, old→new value)
- Allows approval workflows (draft → reviewed → approved)
- Prevents silent overwrites; conflicts surface for human review
- Full rollback capability for erroneous entries

**How to implement:**
```
Postgres trigger on catch/effort tables
→ writes to audit_log (row-level change tracking)
→ Role-based access control (RLS) enforces permissions
→ Approval workflow:
   status ∈ {draft, reviewed, approved}
   Only admins can set status
   Data consumers only see "approved" rows
```

**Why recruiters care:**
- Shows you understand **data governance** (not just dashboards)
- Demonstrates **PostgreSQL triggers** (advanced SQL skill)
- Proves you can build **compliance-ready systems**
- Real-world requirement for multi-stakeholder platforms

### B) AI-Powered Weekly Insight Generator

**What it does:**
Auto-generate plain-language summaries:
> "CPUE in Village X dropped 18% vs last month, mainly driven by reduced effort in pelagic catches. Recommend checking equipment damage reports."

**How to implement responsibly:**
1. **Compute insights first** (Python + SQL):
   - Calculate CPUE change %, effort trend, species shifts
   - Flag significant changes (>15% threshold)
   - Identify root causes (effort down? effort stable but catch down?)

2. **Pass structured data to LLM** (not free-form queries):
   ```python
   insights = {
       "village": "Village X",
       "metric": "CPUE",
       "change_pct": -18,
       "driver": "reduced_effort",
       "context": "pelagic_catch"
   }
   ```

3. **Generate human-readable text only** (no hallucinated data):
   - LLM produces interpretable prose
   - All numbers come from your computed metrics
   - Humans verify before sending to stakeholders

**Why recruiters care:**
- Shows you can **augment analysts with AI** (trendy + valuable)
- Demonstrates **AI literacy** (you know what NOT to do)
- Proves **responsible AI** thinking (governance > hype)
- Differentiates you from "just threw ChatGPT at it" portfolios

---

## 🛠️ Tech Stack (Credible & Industry-Aligned)

| Layer | Technology |
|-------|-----------|
| **Ingestion** | KoboToolbox / Google Forms + custom Python connector |
| **Storage** | PostgreSQL + PostGIS (spatial village data) |
| **Transform** | dbt (data build tool) + SQL |
| **Orchestration** | Airflow (daily DAGs for pipeline) |
| **Analytics** | Python (pandas, statsmodels, scikit-learn) |
| **API** | FastAPI (serve metrics, insights to dashboards) |
| **BI** | Metabase (open-source, lightweight) or Power BI |
| **Auth** | Supabase Auth or JWT (role-based access) |
| **Infrastructure** | Docker + PostgreSQL container + Cloud (AWS/GCP/Heroku) |
| **Monitoring** | Airflow logs + Sentry for error tracking |

---

## 📋 Getting Started

### Prerequisites
- Python 3.9+
- PostgreSQL 13+
- dbt CLI
- Docker (optional but recommended)

### Installation

```bash
# Clone repo
git clone <repo>
cd CoastalPulse

# Set up Python environment
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Set up dbt
dbt deps
dbt debug

# Create PostgreSQL database
createdb coastalpulse

# Run initial setup
python scripts/setup_db.py
```

---

## 📁 Project Structure

```
CoastalPulse/
├── README.md                    # This file
├── requirements.txt             # Python dependencies
├── .env.example                 # Environment variables template
│
├── dbt/                         # dbt transformations
│   ├── dbt_project.yml
│   ├── models/
│   │   ├── staging/             # Raw table cleaning
│   │   ├── marts/               # Analytics-ready tables
│   │   └── intermediate/        # Reusable logic
│   ├── macros/                  # dbt functions
│   └── tests/                   # Data quality tests
│
├── scripts/
│   ├── setup_db.py              # Initial schema setup
│   ├── ingest_kobo.py           # KoboToolbox ingestion
│   ├── generate_insights.py     # Weekly insight generator
│   └── audit_helpers.py         # Audit trail utilities
│
├── airflow/                     # Orchestration
│   ├── dags/
│   │   ├── daily_pipeline.py    # Main ingestion + transform DAG
│   │   └── weekly_insights.py   # Insight generation
│   └── docker-compose.yml
│
├── api/                         # FastAPI service
│   ├── main.py                  # FastAPI app
│   ├── models.py                # Pydantic schemas
│   └── crud.py                  # Database queries
│
├── dashboards/                  # BI configs (Metabase / Power BI)
│   └── metabase_dashboards/
│
├── raw_data/                    # Sample input data
├── clean_data/                  # Test outputs
├── documents/                   # Architecture docs, guides
└── images/                      # Screenshots, diagrams
```

---

## 🎤 Portfolio Pitch (Copy-Paste Ready)

### CV Line
> Built CoastalPulse, an end-to-end analytics platform using Python, SQL, dbt, Airflow, and Metabase to support data-driven coastal resource management. Implemented collaborative workflows with audit trails, automated weekly insights, and role-based access control for 50+ community fisheries stakeholders.

### Portfolio Headline
> **Turning community fisheries data into real-time decisions.**

### Elevator Pitch
> CoastalPulse is a data platform that helps coastal NGOs and fishing communities convert messy, scattered catch & effort data into actionable insights. It combines data engineering (ETL pipeline, dbt transformations), governance (audit trails, approval workflows), and AI (automated weekly summaries) to enable faster, evidence-based management decisions. Built to show real-world impact: faster closures when stocks decline, better resource allocation, and transparent stakeholder collaboration.

---

## 📚 Next Steps

- [ ] Set up PostgreSQL schema & sample data
- [ ] Build dbt models for CPUE & KPI computation
- [ ] Implement audit trail with PostgreSQL triggers
- [ ] Create FastAPI endpoints for dashboards
- [ ] Build Metabase dashboards
- [ ] Implement weekly insight generator
- [ ] Set up Airflow orchestration
- [ ] Add role-based access control (RBAC)
- [ ] Deploy to cloud infrastructure

---

## 📖 Documentation

See `documents/` folder for:
- Architecture diagrams (data flow, ER model)
- dbt style guide & conventions
- SQL audit trail implementation guide
- API documentation
- Dashboard setup guide

---

## 🤝 Contributing

This is a portfolio project. Contributions welcome for feedback & improvements!

---

## 📝 License

MIT License
