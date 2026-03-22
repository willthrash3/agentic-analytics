from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

from app.settings import get_settings


@lru_cache(maxsize=1)
def load_playbook(path: str | Path | None = None) -> dict:
    playbook_path = Path(path or get_settings().action_playbook_path)
    return yaml.safe_load(playbook_path.read_text(encoding="utf-8"))


def match_playbook_actions(
    metric_key: str,
    direction: str,
    delta_value: float,
    gross_impact: float,
    drivers: list[dict],
) -> list[dict]:
    driver_lookup = {item["dimension_name"]: set() for item in drivers}
    for item in drivers:
        driver_lookup.setdefault(item["dimension_name"], set()).add(item["slice_value"])

    recommendations = []
    for rule in load_playbook()["rules"]:
        if metric_key not in rule["metrics"] or rule["direction"] != direction:
            continue
        if not all(expected in driver_lookup.get(dimension, set()) for dimension, expected in rule["driver_patterns"].items()):
            continue

        expected_unit = rule["expected_impact"]["unit"]
        magnitude = abs(gross_impact) if expected_unit == "usd" else abs(delta_value)
        sign = 1.0 if rule["expected_impact"]["benefit_direction"] == "up" else -1.0
        recommendations.append(
            {
                "action_type": rule["action_type"],
                "playbook_rule_id": rule["id"],
                "title": rule["title"],
                "description": rule["description"],
                "approvals_required": rule["approvals_required"],
                "driver_filters": rule["driver_patterns"],
                "outcome_metric": rule["outcome_metric"],
                "expected_impact_value": sign * magnitude * float(rule["expected_impact"]["fraction_of_gross_impact"]),
                "expected_impact_unit": expected_unit,
                "benefit_direction": rule["expected_impact"]["benefit_direction"],
                "rationale": {
                    "matched_metric": metric_key,
                    "outcome_metric": rule["outcome_metric"],
                    "matched_patterns": rule["driver_patterns"],
                    "source": "deterministic_playbook",
                },
            }
        )

    return recommendations


def effectiveness_score(expected_impact_value: float, observed_impact_value: float) -> float:
    if expected_impact_value == 0:
        return 0.0
    score = observed_impact_value / expected_impact_value
    return max(min(score, 2.0), -2.0)
