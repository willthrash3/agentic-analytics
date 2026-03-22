# AGENTS

## Commands

- Start everything: `docker compose up --build`
- Postgres is intentionally not published to the host by default; use `docker compose exec postgres psql ...` if you need direct access inside the stack.
- Reset demo state: `docker compose down -v`
- Seed or reseed from inside the app container: `docker compose run --rm app python -m scripts.seed_demo --reset`
- Inject additional demo data: `docker compose run --rm app python -m scripts.data_injector --days 7 --apply-approved-actions`
- Run tests: `docker compose run --rm app pytest`

## Working Notes

- The app service seeds data, runs dbt, then starts the FastAPI watchtower.
- The semantic layer source of truth is `dbt/models/semantic/semantic_models.yml`.
- The deterministic action rules live in `config/action_playbook.yml`.
- The seeded demo dates to reference in reviews or recordings are March 5, 2026, March 9, 2026, and March 12, 2026.

## Do Not

- Do not execute SQL assembled from unvalidated or model-generated text.
- Do not execute or simulate actions without an explicit approval record.
- Do not bypass JSON/schema validation for any LLM-generated content.
- Do not add autonomous action execution paths to the UI or backend.
- Do not move KPI definitions out of the semantic layer when adding new vertical packs.
