from __future__ import annotations

from datetime import date

import pandas as pd

from app.metrics import compute_metric_frame, compute_metric_scalar, filter_fact_frame
from app.semantic import SemanticCatalog


def rank_drivers(
    fact_frame: pd.DataFrame,
    catalog: SemanticCatalog,
    metric_key: str,
    target_date: date,
    baseline_dates: list[date],
    top_n: int = 12,
) -> list[dict]:
    target_frame = filter_fact_frame(fact_frame, {"metric_date": target_date}) if "metric_date" in fact_frame.columns else fact_frame
    target_frame = fact_frame.loc[fact_frame["metric_date"] == target_date].copy()
    baseline_frame = fact_frame.loc[fact_frame["metric_date"].isin(baseline_dates)].copy()
    if target_frame.empty or baseline_frame.empty:
        return []

    total_actual = compute_metric_scalar(target_frame, catalog, metric_key)
    total_expected = (
        compute_metric_frame(baseline_frame, catalog, metric_key, ["metric_date"])["value"].mean()
        if not baseline_frame.empty
        else 0.0
    )
    total_delta = total_actual - total_expected
    if total_delta == 0:
        return []

    ranked: list[dict] = []
    for dimension_name, definition in catalog.dimensions.items():
        if definition.kind != "categorical":
            continue

        actual_by_slice = compute_metric_frame(target_frame, catalog, metric_key, [dimension_name]).rename(
            columns={"value": "actual_value"}
        )
        expected_by_slice = (
            compute_metric_frame(baseline_frame, catalog, metric_key, ["metric_date", dimension_name])
            .groupby(dimension_name, as_index=False)["value"]
            .mean()
            .rename(columns={"value": "expected_value"})
        )
        merged = actual_by_slice.merge(expected_by_slice, on=dimension_name, how="outer").fillna(0.0)
        merged["contribution_value"] = merged["actual_value"] - merged["expected_value"]
        direction_mask = merged["contribution_value"] >= 0 if total_delta >= 0 else merged["contribution_value"] <= 0
        filtered = merged.loc[direction_mask].copy()
        if filtered.empty:
            continue

        for _, row in filtered.iterrows():
            contribution_value = float(row["contribution_value"])
            contribution_pct = float(abs(contribution_value) / max(abs(total_delta), 1e-6))
            ranked.append(
                {
                    "dimension_name": dimension_name,
                    "slice_value": str(row[dimension_name]),
                    "contribution_value": contribution_value,
                    "contribution_pct": contribution_pct,
                    "actual_value": float(row["actual_value"]),
                    "expected_value": float(row["expected_value"]),
                    "filter_json": {dimension_name: str(row[dimension_name])},
                    "evidence_query": {
                        "sql": f"select metric_date, {dimension_name}, revenue, orders, cost, returns_count, support_tickets, sessions from {catalog.fact_table} where metric_date = :target_date or metric_date = any(:baseline_dates)",
                        "params": {
                            "target_date": target_date.isoformat(),
                            "baseline_dates": [item.isoformat() for item in baseline_dates],
                        },
                    },
                }
            )

    ranked.sort(key=lambda item: abs(item["contribution_value"]), reverse=True)
    for index, item in enumerate(ranked[:top_n], start=1):
        item["rank"] = index
    return ranked[:top_n]
