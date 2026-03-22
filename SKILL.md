---
name: insight-to-action-demo-builder
description: Build or extend an insight-to-action analytics demo that combines dbt semantic metrics, deterministic anomaly detection, driver analysis, approval-gated recommendations, and a watchtower UI. Use when creating new vertical packs such as RCM, manufacturing, retail, or marketing by swapping semantic models, seeded scenarios, and action playbooks.
---

# Insight To Action Demo Builder

Use this repository as the default scaffold for a new vertical pack.

1. Define the fact grain and six or more sliceable dimensions in dbt.
2. Encode KPI definitions in dbt semantic YAML before writing monitor logic.
3. Keep anomaly detection, driver ranking, approvals, and outcome measurement deterministic.
4. Limit LLM usage to narrative, optional hypotheses, and explicitly flagged exploratory actions.
5. Require schema validation before storing or rendering any LLM output.
6. Store action efficacy so future recommendations can be ranked by observed impact.

When creating a new vertical pack:

1. Replace the assumptions in `app/demo_data.py` with the new domain grain, dimensions, and seeded scenarios.
2. Update `dbt/models/semantic/semantic_models.yml` with the new KPI pack.
3. Keep the mart contract stable or update `app/semantic.py` and `app/metrics.py` in tandem.
4. Rewrite `config/action_playbook.yml` so every recommendation remains approval-gated.
5. Preserve the dashboard payload shape exposed by `app/service.py` so the UI does not need a rewrite.
6. Add at least one seeded anomaly per recommended action path.
7. Extend `tests/test_drivers.py` and `tests/test_integration.py` for the new pack.

Use this file as a checklist when building verticals such as:

- healthcare RCM
- manufacturing
- retail
- marketing
