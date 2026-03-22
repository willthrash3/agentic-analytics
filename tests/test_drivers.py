from __future__ import annotations

from datetime import date

import pandas as pd

from app.anomaly import detect_anomalies
from app.demo_data import build_initial_seed_frame
from app.drivers import rank_drivers
from app.metrics import compute_metric_frame
from app.semantic import load_catalog


def test_driver_ranking_surfaces_seeded_checkout_regression():
    anchor_date = date(2026, 3, 18)
    frame = build_initial_seed_frame(anchor_date=anchor_date, history_days=120)
    frame["metric_date"] = pd.to_datetime(frame["metric_date"]).dt.date
    catalog = load_catalog()

    support_series = compute_metric_frame(frame, catalog, "support_tickets", ["metric_date"])
    candidates = detect_anomalies(support_series, lookback_days=21, min_relative_delta=0.12, min_abs_score=2.8)
    candidate = next(item for item in candidates if item["grain_date"] == date(2026, 3, 5))
    baseline_dates = [date.fromisoformat(item) for item in candidate["baseline_dates"]]

    drivers = rank_drivers(frame, catalog, "support_tickets", date(2026, 3, 5), baseline_dates, top_n=12)

    assert any(item["dimension_name"] == "region" and item["slice_value"] == "west" for item in drivers)
    assert any(item["dimension_name"] == "channel" and item["slice_value"] == "paid_search" for item in drivers)
    assert any(item["dimension_name"] == "product_category" and item["slice_value"] == "electronics" for item in drivers)
