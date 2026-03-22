from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd


def select_seasonal_baseline_dates(series_frame: pd.DataFrame, row_index: int) -> list[date]:
    history = series_frame.iloc[:row_index]
    if history.empty:
        return []
    weekday = pd.Timestamp(series_frame.iloc[row_index]["metric_date"]).weekday()
    seasonal = history.loc[pd.to_datetime(history["metric_date"]).dt.weekday == weekday].tail(8)
    if len(seasonal) >= 4:
        return list(seasonal["metric_date"])
    return list(history.tail(28)["metric_date"])


def compute_baseline_frame(series_frame: pd.DataFrame) -> pd.DataFrame:
    frame = series_frame.copy().sort_values("metric_date").reset_index(drop=True)
    frame["metric_date"] = pd.to_datetime(frame["metric_date"]).dt.date

    robust_expected = []
    robust_lower = []
    robust_upper = []
    robust_score = []
    control_expected = []
    control_lower = []
    control_upper = []
    control_score = []
    baseline_dates = []

    for row_index, row in frame.iterrows():
        history = frame.iloc[:row_index]
        if len(history) < 28:
            robust_expected.append(np.nan)
            robust_lower.append(np.nan)
            robust_upper.append(np.nan)
            robust_score.append(np.nan)
            control_expected.append(np.nan)
            control_lower.append(np.nan)
            control_upper.append(np.nan)
            control_score.append(np.nan)
            baseline_dates.append([])
            continue

        seasonal_dates = select_seasonal_baseline_dates(frame, row_index)
        robust_history = history.loc[history["metric_date"].isin(seasonal_dates), "value"]
        if len(robust_history) < 4:
            robust_history = history.tail(28)["value"]
            seasonal_dates = list(history.tail(28)["metric_date"])

        robust_center = float(np.median(robust_history))
        mad = float(np.median(np.abs(robust_history - robust_center)))
        robust_sigma = max(mad * 1.4826, max(abs(robust_center) * 0.03, 1e-6))
        robust_expected.append(robust_center)
        robust_lower.append(robust_center - (3 * robust_sigma))
        robust_upper.append(robust_center + (3 * robust_sigma))
        robust_score.append((row["value"] - robust_center) / robust_sigma)

        control_history = history.tail(28)["value"]
        control_center = float(control_history.mean())
        control_sigma = max(float(control_history.std(ddof=1)), max(abs(control_center) * 0.03, 1e-6))
        control_expected.append(control_center)
        control_lower.append(control_center - (3 * control_sigma))
        control_upper.append(control_center + (3 * control_sigma))
        control_score.append((row["value"] - control_center) / control_sigma)
        baseline_dates.append([item.isoformat() for item in seasonal_dates])

    frame["robust_expected"] = robust_expected
    frame["robust_lower"] = robust_lower
    frame["robust_upper"] = robust_upper
    frame["robust_score"] = robust_score
    frame["control_expected"] = control_expected
    frame["control_lower"] = control_lower
    frame["control_upper"] = control_upper
    frame["control_score"] = control_score
    frame["baseline_dates"] = baseline_dates
    return frame


def detect_anomalies(
    series_frame: pd.DataFrame,
    lookback_days: int,
    min_relative_delta: float,
    min_abs_score: float,
) -> list[dict]:
    scored = compute_baseline_frame(series_frame)
    recent = scored.tail(lookback_days)
    candidates: list[dict] = []

    for _, row in recent.iterrows():
        if pd.isna(row["robust_expected"]) or pd.isna(row["control_expected"]):
            continue

        robust_abs = abs(float(row["robust_score"]))
        control_abs = abs(float(row["control_score"]))
        primary_method = "robust_zscore" if robust_abs >= control_abs else "control_chart"
        expected = float(row["robust_expected"] if primary_method == "robust_zscore" else row["control_expected"])
        lower = float(row["robust_lower"] if primary_method == "robust_zscore" else row["control_lower"])
        upper = float(row["robust_upper"] if primary_method == "robust_zscore" else row["control_upper"])
        actual = float(row["value"])
        delta = actual - expected
        relative_delta = abs(delta) / max(abs(expected), 1e-6)
        flags = int(robust_abs >= min_abs_score) + int(control_abs >= min_abs_score)
        combined_score = float(row["robust_score"] if robust_abs >= control_abs else row["control_score"])

        if flags < 1 or relative_delta < min_relative_delta:
            continue
        if lower <= actual <= upper:
            continue

        severity = min(100.0, (abs(combined_score) * 12.0) + (relative_delta * 100.0) + (flags * 6.0))
        confidence = min(0.99, 0.48 + (flags * 0.16) + (min(abs(combined_score), 6.0) * 0.05))
        candidates.append(
            {
                "grain_date": row["metric_date"],
                "actual_value": actual,
                "expected_value": expected,
                "lower_bound": lower,
                "upper_bound": upper,
                "delta_value": delta,
                "relative_delta": relative_delta,
                "direction": "increase" if delta >= 0 else "decrease",
                "severity": severity,
                "confidence": confidence,
                "baseline_method": primary_method,
                "anomaly_score": combined_score,
                "detector_payload": {
                    "robust_zscore": {
                        "expected": float(row["robust_expected"]),
                        "lower": float(row["robust_lower"]),
                        "upper": float(row["robust_upper"]),
                        "score": float(row["robust_score"]),
                    },
                    "control_chart": {
                        "expected": float(row["control_expected"]),
                        "lower": float(row["control_lower"]),
                        "upper": float(row["control_upper"]),
                        "score": float(row["control_score"]),
                    },
                },
                "baseline_dates": row["baseline_dates"],
            }
        )

    return candidates
