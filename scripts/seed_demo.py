from __future__ import annotations

import argparse

from app.database import init_db
from app.demo_data import ensure_seed_csv
from app.service import AnalyticsService
from app.settings import get_settings
from scripts.common import run_dbt, wait_for_database


def seed_demo(reset: bool = False) -> dict:
    settings = get_settings()
    wait_for_database()
    init_db(drop_existing=reset)
    ensure_seed_csv(settings.seed_path, anchor_date=settings.demo_anchor_date, history_days=settings.history_days, reset=reset)
    run_dbt()
    return AnalyticsService().refresh_insights()


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed or reseed the agentic analytics demo.")
    parser.add_argument("--reset", action="store_true", help="Regenerate the seed CSV and recreate app tables.")
    args = parser.parse_args()
    result = seed_demo(reset=args.reset)
    print(result)


if __name__ == "__main__":
    main()

