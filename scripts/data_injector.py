from __future__ import annotations

import argparse

from app.demo_data import append_future_seed_frame, ensure_seed_csv, load_seed_csv, write_seed_csv
from app.service import AnalyticsService
from app.settings import get_settings
from scripts.common import run_dbt, wait_for_database


def inject_data(days: int = 7, apply_approved_actions: bool = True) -> dict:
    settings = get_settings()
    wait_for_database()
    ensure_seed_csv(settings.seed_path, anchor_date=settings.demo_anchor_date, history_days=settings.history_days, reset=False)

    service = AnalyticsService()
    approved_actions = service.approved_actions_for_injection() if apply_approved_actions else []
    current = load_seed_csv(settings.seed_path)
    combined, impact_summary, end_date = append_future_seed_frame(
        current,
        days=days,
        anchor_date=settings.demo_anchor_date,
        approved_actions=approved_actions,
    )
    write_seed_csv(combined, settings.seed_path)
    run_dbt()
    outcomes = service.record_outcomes(impact_summary, observation_end_date=end_date, window_days=days) if impact_summary else {
        "recorded_outcomes": 0
    }
    refresh = service.refresh_insights()
    return {"days_added": days, "approved_actions_applied": len(approved_actions), **outcomes, **refresh}


def main() -> None:
    parser = argparse.ArgumentParser(description="Append future demo data and optionally simulate approved actions.")
    parser.add_argument("--days", type=int, default=7, help="Number of future days to inject.")
    parser.add_argument(
        "--apply-approved-actions",
        action="store_true",
        help="Apply approved recommendations to matching future data slices.",
    )
    args = parser.parse_args()
    result = inject_data(days=args.days, apply_approved_actions=args.apply_approved_actions)
    print(result)


if __name__ == "__main__":
    main()

