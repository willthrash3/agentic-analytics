from __future__ import annotations

from datetime import date, timedelta

import pandas as pd

from app.anomaly import detect_anomalies


def test_detect_anomalies_flags_large_seasonal_drop():
    start = date(2026, 1, 1)
    dates = [start + timedelta(days=offset) for offset in range(70)]
    values = []
    weekday_profile = {0: 98, 1: 101, 2: 104, 3: 106, 4: 111, 5: 118, 6: 109}
    for offset, current in enumerate(dates):
        baseline = weekday_profile[current.weekday()] + (offset * 0.4)
        if current == date(2026, 3, 7):
            baseline *= 0.48
        values.append(baseline)

    series = pd.DataFrame({"metric_date": dates, "value": values})
    candidates = detect_anomalies(series, lookback_days=14, min_relative_delta=0.15, min_abs_score=3.0)

    assert any(item["grain_date"] == date(2026, 3, 7) and item["direction"] == "decrease" for item in candidates)

