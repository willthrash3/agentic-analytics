# Demo Script

## Goal

Show the full loop in 10 to 15 minutes:

1. Semantic KPI discovery
2. Insight generation
3. Driver evidence
4. Approval workflow
5. Post-action measurement

## Setup

Start the stack:

```bash
docker compose up --build
```

Open `http://localhost:8000`.

## Talk Track

### 1. Open the watchtower

- Point out the ranked insight list on the left.
- Note that the data is seeded through dbt and the KPI definitions come from the semantic YAML.
- Mention the seeded dates explicitly:
  - March 5, 2026
  - March 9, 2026
  - March 12, 2026

### 2. Show the March 5 insight

- Click the `support_tickets` insight for `2026-03-05`.
- Explain:
  - actual versus expected
  - anomaly score and baseline band
  - top drivers: west, paid search, electronics
- In the recommendation panel, approve `Repair the west paid-search electronics checkout path`.

### 3. Show the March 9 insight

- Click the `returns_count` insight for `2026-03-09`.
- Explain the spike and the driver stack:
  - marketplace
  - home
  - expedited
- Approve `Quarantine the defective marketplace home SKUs`.

### 4. Show the March 12 insight

- Click the `gross_margin` insight for `2026-03-12`.
- Explain the carrier surcharge pattern:
  - south
  - expedited
  - enterprise
- Approve `Reroute south enterprise rush shipments`.

### 5. Close the loop

Either click `Inject Future Week` in the UI or run:

```bash
docker compose run --rm app python -m scripts.data_injector --days 7 --apply-approved-actions
```

- Refresh the dashboard if needed.
- Open `Action History`.
- Call out the observed impact and effectiveness entries.
- Explain that the injector appended future rows, reran dbt, and recorded outcomes only for approved actions.

## Suggested Narration

- “The semantic layer defines the KPIs, not the application code.”
- “The anomaly detectors are deterministic and produce explicit expected bounds.”
- “The driver ranking is explainable because every slice has stored evidence metadata.”
- “Recommendations come from a YAML playbook and require approval before any simulated action is applied.”
- “After approval, the injector appends future data so we can measure outcome and update action efficacy.”

## Backup Commands

Reset the dataset:

```bash
docker compose run --rm app python -m scripts.seed_demo --reset
```

Run tests:

```bash
docker compose run --rm app pytest
```
