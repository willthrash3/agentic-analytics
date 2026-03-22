# Execution Plan

- [x] Bootstrap the repo layout, Python project, Docker Compose, and baseline docs.
- [x] Generate deterministic synthetic commerce data with seeded anomalies and a reusable injector.
- [x] Stand up a dbt project with semantic model and metric definitions for KPI discovery.
- [x] Implement deterministic KPI querying, anomaly scoring, and insight persistence.
- [x] Implement deterministic driver analysis with evidence snapshots and drill-down filters.
- [x] Implement approval-gated action recommendations and post-action outcome measurement.
- [x] Build a watchtower UI for ranked insights, KPI charts, drivers, narratives, and action history.
- [x] Add unit and integration tests.
- [x] Finalize README, ARCHITECTURE, DEMO_SCRIPT, AGENTS, and the reusable vertical-pack SKILL.

## Verification Notes

- `pytest` passes locally.
- `docker compose config` validates successfully.
- `docker compose build app` completes successfully.
- `docker compose up -d` starts Postgres and the app successfully, and `http://localhost:8000/api/dashboard` returns `200`.
