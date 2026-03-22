# Architecture

## Overview

```mermaid
flowchart LR
    Seed["Synthetic Seed Generator"] --> CSV["dbt seed CSV"]
    CSV --> DBT["dbt models + semantic YAML"]
    DBT --> PG["Postgres mart table: fct_daily_commerce"]
    PG --> Monitor["Deterministic monitor"]
    Monitor --> Insights["Insight store"]
    PG --> RCA["Driver ranking"]
    RCA --> Insights
    Insights --> Playbook["YAML action playbook"]
    Playbook --> Recs["Action recommendations"]
    Recs --> UI["Watchtower UI"]
    UI --> Decisions["Approval / decline log"]
    Decisions --> Injector["Future data injector"]
    Injector --> CSV
    Injector --> Outcomes["Observed impact + effectiveness"]
    Outcomes --> UI
```

## Components

### 1. Synthetic demo data

- Implemented in [`app/demo_data.py`](./app/demo_data.py)
- Generates a deterministic daily fact table with six dimensions
- Seeds three known anomaly scenarios and supports future-row injection
- Future injection optionally applies approved actions and emits measured impact deltas

### 2. Semantic layer

- dbt models live in [`dbt/models`](./dbt/models)
- Semantic definitions live in [`dbt/models/semantic/semantic_models.yml`](./dbt/models/semantic/semantic_models.yml)
- The app reads the semantic YAML through [`app/semantic.py`](./app/semantic.py)
- The current MVP computes metrics from the semantic definitions inside the application rather than calling a remote semantic API

### 3. Deterministic monitoring

- Implemented in [`app/anomaly.py`](./app/anomaly.py) and [`app/service.py`](./app/service.py)
- Baseline methods:
  - robust seasonal baseline with MAD-derived sigma
  - control-chart baseline with rolling mean and sigma
- Only adverse anomalies become persisted insights

### 4. Root-cause / driver analysis

- Implemented in [`app/drivers.py`](./app/drivers.py)
- Contribution analysis is run one dimension at a time
- The app stores:
  - ranked slices
  - contribution values
  - contribution percentages
  - evidence query metadata

### 5. Recommendation and action loop

- Deterministic playbook defined in [`config/action_playbook.yml`](./config/action_playbook.yml)
- Approval records, outcomes, and action effectiveness are stored in the relational app tables
- The injector updates future seed rows only for approved recommendations

### 6. Watchtower UI

- Implemented with FastAPI templates and local static assets
- Files:
  - [`app/templates/index.html`](./app/templates/index.html)
  - [`app/static/app.js`](./app/static/app.js)
  - [`app/static/app.css`](./app/static/app.css)
- Shows:
  - ranked insights
  - KPI chart with baseline band
  - driver list
  - narrative and hypotheses
  - approval actions
  - action history and effectiveness

## Design Decisions

- Favor deterministic logic for KPI math, anomaly scoring, RCA, and action handling.
- Keep the semantic layer in dbt YAML so new industry packs can swap definitions without rewriting the monitor.
- Keep the UI server-rendered plus local JS to reduce moving parts and keep Docker startup simple.
- Persist decisions and measured outcomes separately so recommendation ranking can evolve from real efficacy.

## Security Posture

- No autonomous action execution. The system requires an explicit approval record before simulation.
- No SQL is produced from model output or free-form text.
- Evidence queries are parameterized and stored only as metadata.
- Narrative output is validated against a schema before it is saved or rendered.
- Untrusted text is treated as data, not instructions.

## Future Extension Points

- Replace the rule-based narrative generator with a constrained LLM client while keeping the same JSON schema contract.
- Add pairwise or hierarchical driver trees on top of the current one-dimension contribution ranking.
- Swap the synthetic seed generator and playbook with vertical packs such as RCM, manufacturing, retail, or marketing.
