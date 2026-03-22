from __future__ import annotations

from pydantic import BaseModel, Field


class Hypothesis(BaseModel):
    title: str
    confidence: str
    basis: str


class NarrativePayload(BaseModel):
    summary: str
    evidence: list[str] = Field(default_factory=list)
    hypotheses: list[Hypothesis] = Field(default_factory=list)
    exploratory_actions: list[str] = Field(default_factory=list)


def _hypothesis_from_drivers(drivers: list[dict]) -> list[Hypothesis]:
    if not drivers:
        return []

    dimensions = {item["dimension_name"]: item["slice_value"] for item in drivers[:3]}
    if {"region", "channel", "product_category"} <= dimensions.keys():
        return [
            Hypothesis(
                title="Channel-specific funnel issue",
                confidence="high",
                basis=(
                    f"The anomaly is concentrated in region={dimensions['region']}, "
                    f"channel={dimensions['channel']}, product_category={dimensions['product_category']}."
                ),
            )
        ]
    if {"channel", "product_category", "fulfillment_mode"} <= dimensions.keys():
        return [
            Hypothesis(
                title="Fulfillment or quality issue",
                confidence="high",
                basis=(
                    f"The spike is isolated to channel={dimensions['channel']}, "
                    f"product_category={dimensions['product_category']}, fulfillment_mode={dimensions['fulfillment_mode']}."
                ),
            )
        ]
    if {"region", "customer_segment", "fulfillment_mode"} <= dimensions.keys():
        return [
            Hypothesis(
                title="Carrier lane or SLA issue",
                confidence="medium",
                basis=(
                    f"The driver mix points to region={dimensions['region']}, "
                    f"customer_segment={dimensions['customer_segment']}, fulfillment_mode={dimensions['fulfillment_mode']}."
                ),
            )
        ]
    return [
        Hypothesis(
            title="Segment-specific operating issue",
            confidence="medium",
            basis="The anomaly is concentrated in a small set of slices rather than across the full portfolio.",
        )
    ]


def build_narrative(
    metric_label: str,
    grain_date: str,
    direction: str,
    actual_value: float,
    expected_value: float,
    anomaly_score: float,
    drivers: list[dict],
) -> dict:
    delta_pct = ((actual_value - expected_value) / expected_value * 100) if expected_value else 0.0
    driver_lines = [
        f"{item['dimension_name']}={item['slice_value']} contributed {item['contribution_value']:.2f} ({item['contribution_pct']:.0%} of the delta)."
        for item in drivers[:3]
    ]
    payload = NarrativePayload(
        summary=(
            f"{metric_label} moved {direction} by {abs(delta_pct):.1f}% versus expected on {grain_date}. "
            f"The anomaly score was {abs(anomaly_score):.2f}."
        ),
        evidence=[
            f"Actual value: {actual_value:.2f}. Expected baseline: {expected_value:.2f}.",
            *driver_lines,
        ],
        hypotheses=_hypothesis_from_drivers(drivers),
    )
    return payload.model_dump()

