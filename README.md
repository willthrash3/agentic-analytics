# Agentic Analytics

Demo-ready watchtower for semantic KPIs, deterministic anomaly detection, explainable driver analysis, approval-gated action recommendations, and post-action outcome tracking.

## What Ships

- FastAPI watchtower UI at `http://localhost:8000`
- Postgres-backed demo data pipeline in Docker Compose
- dbt project with semantic metric definitions in [`dbt/models/semantic/semantic_models.yml`](./dbt/models/semantic/semantic_models.yml)
- Deterministic monitoring with two baseline methods:
  - seasonal robust z-score
  - control-chart limits
- Deterministic driver ranking across six dimensions
- YAML action playbook with approval workflow and effectiveness tracking
- Seeded anomalies on:
  - `2026-03-05` checkout-driven `support_tickets` spike
  - `2026-03-09` `returns_count` spike from marketplace/home expedited orders
  - `2026-03-12` `gross_margin` drop on south expedited shipments

## KPI And Dimension Coverage

Metrics defined in the semantic layer:

- `revenue`
- `orders`
- `sessions`
- `cost`
- `returns_count`
- `support_tickets`
- `gross_margin`
- `conversion_rate`
- `return_rate`
- `support_ticket_rate`
- `average_order_value`

Dimensions available for drill-down:

- `region`
- `channel`
- `product_category`
- `customer_segment`
- `fulfillment_mode`
- `device_type`

## Quick Start

1. Start Docker Desktop or another Docker engine.
2. Run:

```bash
docker compose up --build
```

3. Open `http://localhost:8000`.
4. The app seeds the demo database, runs dbt, materializes insights, and starts the watchtower UI.

Postgres is not published to the host by default. The app talks to it over the internal Compose network, which avoids collisions with local databases already using `5432`.

The first boot takes a few minutes because dbt seeds and models `92,160` demo fact rows before the API starts.

## Common Commands

Reset the demo and regenerate the seeded dataset:

```bash
docker compose run --rm app python -m scripts.seed_demo --reset
```

Append seven future days and apply any approved actions:

```bash
docker compose run --rm app python -m scripts.data_injector --days 7 --apply-approved-actions
```

Run tests:

```bash
docker compose run --rm app pytest
```

Stop and clear the database volume:

```bash
docker compose down -v
```

## How Monitoring Works

1. The app discovers metric and dimension definitions from the dbt semantic YAML.
2. It queries the dbt-built `fct_daily_commerce` fact table.
3. For each monitored KPI it computes:
   - seasonal robust baseline
   - control-chart baseline
   - anomaly score, confidence, bounds, and estimated business impact
4. Adverse anomalies become `Insight` records.
5. Driver ranking computes the top contributing slices and stores the evidence query metadata.
6. Matching playbook rules create approval-gated recommendations.
7. The injector appends new fact rows and can simulate approved actions, after which the app records observed impact and updates action effectiveness.

## Repository Layout

- [`app`](./app): FastAPI app, analytics logic, UI assets
- [`config/action_playbook.yml`](./config/action_playbook.yml): deterministic action rules
- [`dbt`](./dbt): models, seeds, semantic definitions, dbt profile
- [`scripts`](./scripts): seed and injector entrypoints
- [`tests`](./tests): unit and integration coverage

## Security Posture

- No action is executed or simulated without an approval record.
- No SQL is generated from model or user text.
- Narrative output is schema-validated before storage and rendering.
- External text in the synthetic dataset is never treated as executable instructions.

See [`ARCHITECTURE.md`](./ARCHITECTURE.md), [`DEMO_SCRIPT.md`](./DEMO_SCRIPT.md), [`AGENTS.md`](./AGENTS.md), and [`SKILL.md`](./SKILL.md) for the operator guide and extension path.
