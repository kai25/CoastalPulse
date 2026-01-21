# CoastalPulse dbt Project

Data transformations for community fisheries analytics. This dbt project cleans raw ingestion data, standardizes metrics, and computes KPIs for dashboards and insights.

## Quick Start

### 1. Install dependencies

```bash
pip install dbt-postgres dbt-utils
dbt deps
```

### 2. Configure database connection

Create `~/.dbt/profiles.yml` or set environment variables:

```bash
export DB_HOST=localhost
export DB_USER=coastalpulse_dev
export DB_PASSWORD=your_password
```

### 3. Run transformations

```bash
# Development (view materialization)
dbt run --select tag:daily

# Full pipeline
dbt run

# Test data quality
dbt test

# Generate docs
dbt docs generate
dbt docs serve
```

## Project Structure

### Models by Layer

#### Staging (`models/staging/`)
- `stg_catch.sql` — Cleans raw catch data, standardizes species names, validates
- `stg_effort.sql` — Cleans effort data, standardizes effort units

#### Intermediate (`models/intermediate/`)
- Reusable business logic (as needed)

#### Marts (`models/marts/`)
- **Dimensions:** `dim_date`, `dim_species`, `dim_village`
- **Facts:** `fact_catch_effort` (joined daily data), `fact_kpis_daily` (computed metrics)
- **Summary:** `mart_cpue_daily` (enriched with dimensions), `mart_kpis_weekly` (aggregated for dashboards)

### Macros (`macros/`)
- `standardize_effort()` — Convert effort to fisher-hours, normalized by method
- `calculate_cpue()` — CPUE with null handling
- `flag_anomalies()` — Outlier detection (N std deviations)

### Data Files (`data/`)
- `species_lookup.csv` — Species name mapping
- `village_master.csv` — Village metadata

### Tests (`tests/`)
- Generic test `cpue_change_within_threshold` — Flag CPUE swings >50% WoW

## Key Transformations

### Species Standardization
Raw species names (e.g., "trevally", "big jack", "travely") are matched to canonical names using `species_lookup.csv`. Unmatched entries are flagged in `species_matched` column.

### Effort Standardization
Effort is normalized to **fisher-hours** with fishing method adjustments:
- Hand line: 1.0x multiplier
- Net: 0.8x multiplier (more efficient)
- Trap: 0.6x multiplier (passive)

### CPUE Computation
$$\text{CPUE} = \frac{\text{Catch (kg)}}{\text{Standardized Effort (fisher-hours)}}$$

Aggregated daily, then weekly with week-over-week % change for trend analysis.

## Development Workflow

1. **Add raw data to staging models** → clean, validate, standardize
2. **Join in intermediate/fact tables** → combine catch + effort
3. **Compute KPIs** → CPUE, trends, anomalies
4. **Aggregate in summary marts** → ready for dashboards
5. **Test & document** → YAML tests, column descriptions

## Configuration

See `dbt_project.yml` for:
- Data quality thresholds (outlier detection, missing data %)
- Business thresholds (min effort, significant change %)
- Schema names, materialization settings
- Variable definitions

## Best Practices

- All staging models use `view` materialization (lightweight)
- Fact/mart tables use `table` materialization (indexed, fast queries)
- All models tagged with layer (`staging`, `marts`, `daily`, `weekly`)
- Documentation in YAML; SQL comments for complex logic
- Tests on primary keys, not nulls, valid values, custom thresholds

## Next: Database Setup

See `scripts/setup_db.py` to initialize raw schema and audit table.

## Next: Orchestration

See `airflow/dags/` for daily pipeline scheduling.
