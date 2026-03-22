from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from hashlib import sha256
from itertools import product
from pathlib import Path
from typing import Iterable

import pandas as pd


DIMENSION_VALUES = {
    "region": ["north", "south", "east", "west"],
    "channel": ["direct", "paid_search", "marketplace", "partner"],
    "product_category": ["electronics", "home", "apparel", "beauty"],
    "customer_segment": ["consumer", "small_business", "enterprise"],
    "fulfillment_mode": ["standard", "expedited"],
    "device_type": ["desktop", "mobile"],
}

REGION_FACTOR = {"north": 1.03, "south": 0.94, "east": 0.99, "west": 1.08}
CHANNEL_FACTOR = {"direct": 1.00, "paid_search": 1.28, "marketplace": 0.84, "partner": 0.73}
CATEGORY_FACTOR = {"electronics": 1.18, "home": 1.08, "apparel": 0.94, "beauty": 0.88}
SEGMENT_FACTOR = {"consumer": 1.00, "small_business": 1.13, "enterprise": 1.36}
FULFILLMENT_FACTOR = {"standard": 1.00, "expedited": 0.91}
DEVICE_FACTOR = {"desktop": 0.96, "mobile": 1.08}


@dataclass(frozen=True)
class ApprovedAction:
    recommendation_id: int
    action_type: str
    target_metric: str
    benefit_direction: str
    filters: dict[str, str]


def stable_ratio(*parts: object, low: float = -0.05, high: float = 0.05) -> float:
    digest = sha256("|".join(map(str, parts)).encode("utf-8")).hexdigest()
    value = int(digest[:12], 16) / float(16**12 - 1)
    return low + (high - low) * value


def daterange(start: date, end: date) -> Iterable[date]:
    current = start
    while current <= end:
        yield current
        current += timedelta(days=1)


def scenario_dates(anchor_date: date) -> dict[str, set[date]]:
    return {
        "checkout_regression": {anchor_date - timedelta(days=13)},
        "supplier_defect": {anchor_date - timedelta(days=9)},
        "carrier_surcharge": {anchor_date - timedelta(days=6)},
    }


def matching_filters(row_dims: dict[str, str], filters: dict[str, str]) -> bool:
    return all(row_dims.get(key) == value for key, value in filters.items())


def base_metric_bundle(metric_date: date, date_index: int, row_dims: dict[str, str]) -> dict[str, float]:
    weekly_factor = {0: 0.95, 1: 0.98, 2: 1.00, 3: 1.02, 4: 1.08, 5: 1.15, 6: 1.09}[metric_date.weekday()]
    trend_factor = 1 + (date_index * 0.0012)
    demand_factor = (
        REGION_FACTOR[row_dims["region"]]
        * CHANNEL_FACTOR[row_dims["channel"]]
        * CATEGORY_FACTOR[row_dims["product_category"]]
        * SEGMENT_FACTOR[row_dims["customer_segment"]]
        * FULFILLMENT_FACTOR[row_dims["fulfillment_mode"]]
        * DEVICE_FACTOR[row_dims["device_type"]]
    )
    session_noise = 1 + stable_ratio(metric_date, *row_dims.values(), "sessions", low=-0.08, high=0.08)
    sessions = max(42, round(320 * weekly_factor * trend_factor * demand_factor * session_noise))

    conversion_base = 0.032
    conversion_factor = (
        {"north": 1.01, "south": 0.93, "east": 1.00, "west": 1.06}[row_dims["region"]]
        * {"direct": 1.12, "paid_search": 0.94, "marketplace": 0.89, "partner": 1.02}[row_dims["channel"]]
        * {"electronics": 0.94, "home": 1.03, "apparel": 1.07, "beauty": 1.11}[row_dims["product_category"]]
        * {"consumer": 1.00, "small_business": 1.08, "enterprise": 1.15}[row_dims["customer_segment"]]
        * {"standard": 1.00, "expedited": 1.04}[row_dims["fulfillment_mode"]]
        * {"desktop": 1.09, "mobile": 0.93}[row_dims["device_type"]]
    )
    conversion_rate = conversion_base * conversion_factor * (
        1 + stable_ratio(metric_date, *row_dims.values(), "conversion", low=-0.05, high=0.05)
    )
    orders = max(1, round(sessions * conversion_rate))

    aov = 82 * (
        {"north": 1.02, "south": 0.96, "east": 1.00, "west": 1.06}[row_dims["region"]]
        * {"direct": 1.03, "paid_search": 0.99, "marketplace": 0.95, "partner": 1.05}[row_dims["channel"]]
        * {"electronics": 1.45, "home": 1.18, "apparel": 0.78, "beauty": 0.71}[row_dims["product_category"]]
        * {"consumer": 1.00, "small_business": 1.17, "enterprise": 1.42}[row_dims["customer_segment"]]
    )
    aov *= 1 + stable_ratio(metric_date, *row_dims.values(), "aov", low=-0.03, high=0.03)
    revenue = round(orders * aov, 2)

    cost_ratio = 0.58 * (
        {"electronics": 1.04, "home": 0.99, "apparel": 0.93, "beauty": 0.88}[row_dims["product_category"]]
        * {"direct": 0.98, "paid_search": 1.04, "marketplace": 1.06, "partner": 1.01}[row_dims["channel"]]
        * {"standard": 0.96, "expedited": 1.11}[row_dims["fulfillment_mode"]]
        * {"consumer": 0.97, "small_business": 1.00, "enterprise": 1.05}[row_dims["customer_segment"]]
    )
    cost_ratio += stable_ratio(metric_date, *row_dims.values(), "cost", low=-0.015, high=0.015)
    cost = round(revenue * min(max(cost_ratio, 0.34), 0.88), 2)

    return_rate = 0.045 * (
        {"electronics": 1.06, "home": 1.00, "apparel": 1.13, "beauty": 0.82}[row_dims["product_category"]]
        * {"direct": 0.97, "paid_search": 1.03, "marketplace": 1.10, "partner": 0.94}[row_dims["channel"]]
        * {"standard": 0.98, "expedited": 1.08}[row_dims["fulfillment_mode"]]
    )
    return_rate *= 1 + stable_ratio(metric_date, *row_dims.values(), "returns", low=-0.06, high=0.06)
    returns_count = max(
        0,
        round((orders * return_rate) + stable_ratio(metric_date, *row_dims.values(), "return-count-bias", low=-0.35, high=0.35)),
    )

    support_rate = 0.031 * (
        {"electronics": 1.04, "home": 1.00, "apparel": 0.98, "beauty": 0.94}[row_dims["product_category"]]
        * {"direct": 0.96, "paid_search": 1.03, "marketplace": 1.10, "partner": 0.95}[row_dims["channel"]]
        * {"consumer": 1.00, "small_business": 1.05, "enterprise": 1.12}[row_dims["customer_segment"]]
    )
    support_rate *= 1 + stable_ratio(metric_date, *row_dims.values(), "support", low=-0.05, high=0.05)
    support_tickets = max(
        0,
        round(
            (orders * support_rate)
            + (returns_count * 0.32)
            + stable_ratio(metric_date, *row_dims.values(), "support-count-bias", low=-0.45, high=0.45)
        ),
    )

    return {
        "sessions": float(sessions),
        "orders": float(orders),
        "revenue": float(revenue),
        "cost": float(cost),
        "returns_count": float(returns_count),
        "support_tickets": float(support_tickets),
    }


def apply_seed_scenarios(metrics: dict[str, float], metric_date: date, row_dims: dict[str, str], anchor_date: date) -> str:
    dates = scenario_dates(anchor_date)
    scenario_key = "baseline"

    if metric_date in dates["checkout_regression"] and matching_filters(
        row_dims,
        {"region": "west", "channel": "paid_search"},
    ):
        if row_dims["product_category"] == "electronics":
            metrics["sessions"] = round(metrics["sessions"] * 0.74, 0)
            metrics["orders"] = round(max(1.0, metrics["orders"] * 0.08), 0)
            metrics["revenue"] = round(metrics["revenue"] * 0.09, 2)
            metrics["cost"] = round(metrics["cost"] * 0.18, 2)
            metrics["support_tickets"] = round(max(metrics["support_tickets"] * 3.3, metrics["orders"] * 0.28), 0)
        else:
            metrics["sessions"] = round(metrics["sessions"] * 0.86, 0)
            metrics["orders"] = round(max(1.0, metrics["orders"] * 0.32), 0)
            metrics["revenue"] = round(metrics["revenue"] * 0.33, 2)
            metrics["cost"] = round(metrics["cost"] * 0.42, 2)
            metrics["support_tickets"] = round(max(metrics["support_tickets"] * 1.8, metrics["orders"] * 0.18), 0)
        scenario_key = "checkout_regression"

    if metric_date in dates["supplier_defect"] and matching_filters(
        row_dims,
        {"channel": "marketplace", "product_category": "home", "fulfillment_mode": "expedited"},
    ):
        metrics["returns_count"] = round(max(metrics["returns_count"] * 4.8, metrics["orders"] * 0.18), 0)
        metrics["support_tickets"] = round(max(metrics["support_tickets"] * 1.9, metrics["orders"] * 0.11), 0)
        metrics["cost"] = round(metrics["cost"] * 1.08, 2)
        metrics["revenue"] = round(metrics["revenue"] * 0.96, 2)
        scenario_key = "supplier_defect"

    if metric_date in dates["carrier_surcharge"] and matching_filters(
        row_dims,
        {"region": "south", "fulfillment_mode": "expedited"},
    ):
        metrics["cost"] = round(metrics["cost"] * 2.12, 2)
        metrics["revenue"] = round(metrics["revenue"] * 0.93, 2)
        metrics["support_tickets"] = round(max(metrics["support_tickets"] * 1.55, metrics["orders"] * 0.1), 0)
        scenario_key = "carrier_surcharge"

    return scenario_key


def apply_action_effect(metrics: dict[str, float], action: ApprovedAction) -> None:
    if action.action_type == "repair-checkout-flow":
        metrics["sessions"] = round(metrics["sessions"] * 1.04, 0)
        metrics["orders"] = round(metrics["orders"] * 1.24, 0)
        metrics["revenue"] = round(metrics["revenue"] * 1.26, 2)
        metrics["cost"] = round(metrics["cost"] * 1.18, 2)
        metrics["support_tickets"] = round(max(0.0, metrics["support_tickets"] * 0.8), 0)
    elif action.action_type == "quarantine-defective-skus":
        metrics["returns_count"] = round(max(0.0, metrics["returns_count"] * 0.48), 0)
        metrics["support_tickets"] = round(max(0.0, metrics["support_tickets"] * 0.84), 0)
        metrics["revenue"] = round(metrics["revenue"] * 1.02, 2)
    elif action.action_type == "reroute-rush-shipments":
        metrics["cost"] = round(metrics["cost"] * 0.88, 2)
        metrics["support_tickets"] = round(max(0.0, metrics["support_tickets"] * 0.9), 0)
        metrics["revenue"] = round(metrics["revenue"] * 1.01, 2)


def metric_value(metrics: dict[str, float], metric_key: str) -> float:
    if metric_key == "revenue":
        return float(metrics["revenue"])
    if metric_key == "orders":
        return float(metrics["orders"])
    if metric_key == "returns_count":
        return float(metrics["returns_count"])
    if metric_key == "support_tickets":
        return float(metrics["support_tickets"])
    if metric_key == "gross_margin":
        return float(metrics["revenue"] - metrics["cost"])
    if metric_key == "conversion_rate":
        return float(metrics["orders"] / metrics["sessions"]) if metrics["sessions"] else 0.0
    if metric_key == "return_rate":
        return float(metrics["returns_count"] / metrics["orders"]) if metrics["orders"] else 0.0
    if metric_key == "support_ticket_rate":
        return float(metrics["support_tickets"] / metrics["orders"]) if metrics["orders"] else 0.0
    raise KeyError(f"Unsupported metric {metric_key}")


def new_impact_state(action: ApprovedAction) -> dict[str, float | str]:
    state: dict[str, float | str] = {
        "metric_key": action.target_metric,
        "benefit_direction": action.benefit_direction,
        "value_delta": 0.0,
    }
    if action.target_metric == "conversion_rate":
        state.update({"orders_before": 0.0, "orders_after": 0.0, "sessions_before": 0.0, "sessions_after": 0.0})
    elif action.target_metric == "return_rate":
        state.update({"returns_before": 0.0, "returns_after": 0.0, "orders_before": 0.0, "orders_after": 0.0})
    elif action.target_metric == "support_ticket_rate":
        state.update({"tickets_before": 0.0, "tickets_after": 0.0, "orders_before": 0.0, "orders_after": 0.0})
    return state


def update_impact_state(state: dict[str, float | str], before: dict[str, float], after: dict[str, float]) -> None:
    metric_key = state["metric_key"]
    if metric_key == "conversion_rate":
        state["orders_before"] += before["orders"]
        state["orders_after"] += after["orders"]
        state["sessions_before"] += before["sessions"]
        state["sessions_after"] += after["sessions"]
    elif metric_key == "return_rate":
        state["returns_before"] += before["returns_count"]
        state["returns_after"] += after["returns_count"]
        state["orders_before"] += before["orders"]
        state["orders_after"] += after["orders"]
    elif metric_key == "support_ticket_rate":
        state["tickets_before"] += before["support_tickets"]
        state["tickets_after"] += after["support_tickets"]
        state["orders_before"] += before["orders"]
        state["orders_after"] += after["orders"]
    else:
        state["value_delta"] += metric_value(after, str(metric_key)) - metric_value(before, str(metric_key))


def finalize_impact_state(state: dict[str, float | str]) -> float:
    metric_key = state["metric_key"]
    if metric_key == "conversion_rate":
        before = (state["orders_before"] / state["sessions_before"]) if state["sessions_before"] else 0.0
        after = (state["orders_after"] / state["sessions_after"]) if state["sessions_after"] else 0.0
        return float(after - before)
    if metric_key == "return_rate":
        before = (state["returns_before"] / state["orders_before"]) if state["orders_before"] else 0.0
        after = (state["returns_after"] / state["orders_after"]) if state["orders_after"] else 0.0
        return float(after - before)
    if metric_key == "support_ticket_rate":
        before = (state["tickets_before"] / state["orders_before"]) if state["orders_before"] else 0.0
        after = (state["tickets_after"] / state["orders_after"]) if state["orders_after"] else 0.0
        return float(after - before)
    return float(state["value_delta"])


def generate_rows(start_date: date, end_date: date, anchor_date: date, approved_actions: list[ApprovedAction] | None = None):
    approved_actions = approved_actions or []
    impacts = {action.recommendation_id: new_impact_state(action) for action in approved_actions}
    rows: list[dict[str, object]] = []

    for date_index, metric_date in enumerate(daterange(start_date, end_date)):
        for dimension_values in product(*DIMENSION_VALUES.values()):
            row_dims = dict(zip(DIMENSION_VALUES.keys(), dimension_values))
            metrics = base_metric_bundle(metric_date, date_index, row_dims)
            scenario_key = apply_seed_scenarios(metrics, metric_date, row_dims, anchor_date)

            for action in approved_actions:
                if matching_filters(row_dims, action.filters):
                    before = metrics.copy()
                    apply_action_effect(metrics, action)
                    update_impact_state(impacts[action.recommendation_id], before, metrics)
                    if scenario_key == "baseline":
                        scenario_key = "action_recovery"

            rows.append(
                {
                    "row_id": f"{metric_date.isoformat()}|{'|'.join(dimension_values)}",
                    "metric_date": metric_date.isoformat(),
                    **row_dims,
                    "sessions": int(metrics["sessions"]),
                    "orders": int(metrics["orders"]),
                    "revenue": round(metrics["revenue"], 2),
                    "cost": round(metrics["cost"], 2),
                    "returns_count": int(metrics["returns_count"]),
                    "support_tickets": int(metrics["support_tickets"]),
                    "scenario_key": scenario_key,
                    "scenario_note": {
                        "baseline": "Normal seasonal pattern.",
                        "checkout_regression": "Paid search electronics checkout regression in the west.",
                        "supplier_defect": "Marketplace home supplier defect causing elevated returns.",
                        "carrier_surcharge": "Expedited enterprise shipments hit by carrier surcharge.",
                        "action_recovery": "Approved action simulation applied.",
                    }[scenario_key],
                }
            )

    impact_summary = {
        recommendation_id: {
            "metric_key": state["metric_key"],
            "benefit_direction": state["benefit_direction"],
            "observed_impact_value": finalize_impact_state(state),
        }
        for recommendation_id, state in impacts.items()
    }
    return pd.DataFrame(rows), impact_summary


def build_initial_seed_frame(anchor_date: date, history_days: int) -> pd.DataFrame:
    start_date = anchor_date - timedelta(days=history_days - 1)
    frame, _ = generate_rows(start_date, anchor_date, anchor_date=anchor_date)
    return frame


def append_future_seed_frame(
    existing: pd.DataFrame,
    days: int,
    anchor_date: date,
    approved_actions: list[ApprovedAction] | None = None,
):
    last_date = pd.to_datetime(existing["metric_date"]).dt.date.max()
    start_date = last_date + timedelta(days=1)
    end_date = start_date + timedelta(days=days - 1)
    future, impacts = generate_rows(start_date, end_date, anchor_date=anchor_date, approved_actions=approved_actions)
    combined = pd.concat([existing, future], ignore_index=True)
    return combined, impacts, end_date


def write_seed_csv(frame: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.sort_values(["metric_date", *DIMENSION_VALUES.keys()]).to_csv(path, index=False)


def load_seed_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path)


def ensure_seed_csv(path: Path, anchor_date: date, history_days: int, reset: bool = False) -> None:
    if reset or not path.exists():
        frame = build_initial_seed_frame(anchor_date=anchor_date, history_days=history_days)
        write_seed_csv(frame, path)
