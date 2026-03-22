from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import select

from app.actions import effectiveness_score, match_playbook_actions
from app.anomaly import compute_baseline_frame, detect_anomalies
from app.database import session_scope
from app.demo_data import ApprovedAction
from app.drivers import rank_drivers
from app.metrics import build_fact_query, compute_metric_frame, compute_metric_scalar, load_fact_frame
from app.models import ActionDecision, ActionEffectiveness, ActionOutcome, ActionRecommendation, Insight, InsightDriver, utcnow
from app.narratives import build_narrative
from app.semantic import load_catalog
from app.settings import get_settings


MONITORED_METRICS = {
    "revenue": {"good_direction": "increase", "min_relative_delta": 0.16, "min_abs_score": 3.2},
    "orders": {"good_direction": "increase", "min_relative_delta": 0.16, "min_abs_score": 3.2},
    "gross_margin": {"good_direction": "increase", "min_relative_delta": 0.16, "min_abs_score": 3.1},
    "conversion_rate": {"good_direction": "increase", "min_relative_delta": 0.14, "min_abs_score": 3.0},
    "returns_count": {"good_direction": "decrease", "min_relative_delta": 0.12, "min_abs_score": 2.8},
    "support_tickets": {"good_direction": "decrease", "min_relative_delta": 0.12, "min_abs_score": 2.8},
}


class AnalyticsService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.catalog = load_catalog()

    def _is_adverse(self, metric_key: str, direction: str) -> bool:
        good_direction = MONITORED_METRICS[metric_key]["good_direction"]
        return (good_direction == "increase" and direction == "decrease") or (
            good_direction == "decrease" and direction == "increase"
        )

    def _estimate_business_impact(self, metric_key: str, delta_value: float, target_frame) -> float:
        average_order_value = compute_metric_scalar(target_frame, self.catalog, "average_order_value")
        orders = compute_metric_scalar(target_frame, self.catalog, "orders")
        sessions = compute_metric_scalar(target_frame, self.catalog, "sessions")
        if metric_key in {"revenue", "gross_margin"}:
            return float(delta_value)
        if metric_key == "orders":
            return float(delta_value * average_order_value)
        if metric_key == "conversion_rate":
            return float(delta_value * sessions * average_order_value)
        if metric_key == "return_rate":
            return float(-(delta_value * orders * average_order_value))
        if metric_key == "support_ticket_rate":
            return float(-(delta_value * orders * 18.0))
        if metric_key == "returns_count":
            return float(-(delta_value * average_order_value))
        if metric_key == "support_tickets":
            return float(-(delta_value * 18.0))
        return float(delta_value)

    def _ensure_effectiveness_row(self, session, action_type: str) -> ActionEffectiveness:
        record = session.get(ActionEffectiveness, action_type)
        if record is None:
            record = ActionEffectiveness(action_type=action_type)
            session.add(record)
            session.flush()
        return record

    def _serialize_driver_records(self, insight: Insight) -> list[dict]:
        return [
            {
                "rank": driver.rank,
                "dimension_name": driver.dimension_name,
                "slice_value": driver.slice_value,
                "contribution_value": driver.contribution_value,
                "contribution_pct": driver.contribution_pct,
                "actual_value": driver.actual_value,
                "expected_value": driver.expected_value,
                "evidence_query": driver.evidence_query,
                "filter_json": driver.filter_json,
            }
            for driver in sorted(insight.drivers, key=lambda item: item.rank)
        ]

    def _ensure_recommendations_for_insight(self, session, insight: Insight, drivers: list[dict] | None = None) -> int:
        if insight.recommendations:
            return 0

        driver_payload = drivers if drivers is not None else self._serialize_driver_records(insight)
        if not driver_payload:
            return 0

        delta_value = float(insight.detector_payload.get("delta_value", insight.actual_value - insight.expected_value))
        recommendations = match_playbook_actions(
            metric_key=insight.metric_key,
            direction=insight.direction,
            delta_value=delta_value,
            gross_impact=insight.gross_impact,
            drivers=driver_payload,
        )
        for recommendation in recommendations:
            session.add(
                ActionRecommendation(
                    insight_id=insight.id,
                    action_type=recommendation["action_type"],
                    playbook_rule_id=recommendation["playbook_rule_id"],
                    title=recommendation["title"],
                    description=recommendation["description"],
                    approvals_required=recommendation["approvals_required"],
                    source="playbook",
                    driver_filters=recommendation["driver_filters"],
                    expected_impact_value=recommendation["expected_impact_value"],
                    expected_impact_unit=recommendation["expected_impact_unit"],
                    benefit_direction=recommendation["benefit_direction"],
                    rationale=recommendation["rationale"],
                    exploratory=False,
                )
            )
            effectiveness = self._ensure_effectiveness_row(session, recommendation["action_type"])
            effectiveness.recommendations_count += 1
        return len(recommendations)

    def refresh_insights(self) -> dict[str, int]:
        fact_frame = load_fact_frame(self.catalog)
        created = 0

        with session_scope() as session:
            existing = {
                (insight.metric_key, insight.grain_date): insight
                for insight in session.scalars(select(Insight)).all()
            }

            for metric_key, config in MONITORED_METRICS.items():
                series = compute_metric_frame(fact_frame, self.catalog, metric_key, ["metric_date"])
                candidates = detect_anomalies(
                    series,
                    lookback_days=self.settings.monitor_lookback_days,
                    min_relative_delta=config["min_relative_delta"],
                    min_abs_score=config["min_abs_score"],
                )

                for candidate in candidates:
                    grain_date = candidate["grain_date"]
                    if not self._is_adverse(metric_key, candidate["direction"]):
                        continue
                    existing_insight = existing.get((metric_key, grain_date))
                    if existing_insight is not None:
                        self._ensure_recommendations_for_insight(session, existing_insight)
                        continue

                    target_frame = fact_frame.loc[fact_frame["metric_date"] == grain_date].copy()
                    baseline_dates = [date.fromisoformat(item) for item in candidate["baseline_dates"]]
                    drivers = rank_drivers(fact_frame, self.catalog, metric_key, grain_date, baseline_dates)
                    gross_impact = self._estimate_business_impact(metric_key, candidate["delta_value"], target_frame)
                    narrative = build_narrative(
                        metric_label=self.catalog.metrics[metric_key].label,
                        grain_date=grain_date.isoformat(),
                        direction=candidate["direction"],
                        actual_value=candidate["actual_value"],
                        expected_value=candidate["expected_value"],
                        anomaly_score=candidate["anomaly_score"],
                        drivers=drivers,
                    )
                    evidence_sql, evidence_params = build_fact_query(
                        self.catalog.fact_table,
                        start_date=min(baseline_dates) if baseline_dates else grain_date,
                        end_date=grain_date,
                    )
                    evidence_params = {
                        key: value.isoformat() if hasattr(value, "isoformat") else value for key, value in evidence_params.items()
                    }
                    insight = Insight(
                        metric_key=metric_key,
                        metric_label=self.catalog.metrics[metric_key].label,
                        grain_date=grain_date,
                        severity=candidate["severity"],
                        direction=candidate["direction"],
                        actual_value=candidate["actual_value"],
                        expected_value=candidate["expected_value"],
                        lower_bound=candidate["lower_bound"],
                        upper_bound=candidate["upper_bound"],
                        anomaly_score=candidate["anomaly_score"],
                        confidence=candidate["confidence"],
                        gross_impact=gross_impact,
                        impact_unit="usd",
                        baseline_method=candidate["baseline_method"],
                        detector_payload={
                            **candidate["detector_payload"],
                            "delta_value": candidate["delta_value"],
                            "relative_delta": candidate["relative_delta"],
                        },
                        evidence_snapshot={
                            "fact_query": {"sql": evidence_sql, "params": evidence_params},
                            "baseline_dates": [item.isoformat() for item in baseline_dates],
                            "driver_filters": [item["filter_json"] for item in drivers],
                        },
                        narrative_payload=narrative,
                    )
                    session.add(insight)
                    session.flush()

                    for driver in drivers:
                        session.add(
                            InsightDriver(
                                insight_id=insight.id,
                                rank=driver["rank"],
                                dimension_name=driver["dimension_name"],
                                slice_value=driver["slice_value"],
                                contribution_value=driver["contribution_value"],
                                contribution_pct=driver["contribution_pct"],
                                actual_value=driver["actual_value"],
                                expected_value=driver["expected_value"],
                                evidence_query=driver["evidence_query"],
                                filter_json=driver["filter_json"],
                            )
                        )

                    self._ensure_recommendations_for_insight(session, insight, drivers=drivers)

                    existing[(metric_key, grain_date)] = insight
                    created += 1

        return {"created_insights": created}

    def _serialize_recommendation(self, recommendation: ActionRecommendation) -> dict:
        return {
            "id": recommendation.id,
            "action_type": recommendation.action_type,
            "title": recommendation.title,
            "description": recommendation.description,
            "approval_status": recommendation.approval_status,
            "approvals_required": recommendation.approvals_required,
            "source": recommendation.source,
            "driver_filters": recommendation.driver_filters,
            "expected_impact_value": recommendation.expected_impact_value,
            "expected_impact_unit": recommendation.expected_impact_unit,
            "benefit_direction": recommendation.benefit_direction,
            "rationale": recommendation.rationale,
            "decisions": [
                {
                    "decision": decision.decision,
                    "actor": decision.actor,
                    "notes": decision.notes,
                    "decided_at": decision.decided_at.isoformat(),
                }
                for decision in recommendation.decisions
            ],
            "outcomes": [
                {
                    "observed_impact_value": outcome.observed_impact_value,
                    "observed_impact_unit": outcome.observed_impact_unit,
                    "measurement_window_days": outcome.measurement_window_days,
                    "observation_end_date": outcome.observation_end_date.isoformat(),
                    "details": outcome.details,
                }
                for outcome in recommendation.outcomes
            ],
        }

    def _chart_payload(self, metric_key: str, focus_date: date) -> dict:
        start_date = focus_date - timedelta(days=42)
        series = compute_metric_frame(load_fact_frame(self.catalog, start_date=start_date, end_date=focus_date), self.catalog, metric_key, ["metric_date"])
        scored = compute_baseline_frame(series)
        return {
            "dates": [item.isoformat() for item in scored["metric_date"]],
            "actual": [round(float(item), 4) for item in scored["value"]],
            "expected": [None if item != item else round(float(item), 4) for item in scored["robust_expected"]],
            "lower": [None if item != item else round(float(item), 4) for item in scored["robust_lower"]],
            "upper": [None if item != item else round(float(item), 4) for item in scored["robust_upper"]],
        }

    def dashboard_payload(self, selected_insight_id: int | None = None) -> dict:
        with session_scope() as session:
            insights = session.scalars(select(Insight).order_by(Insight.severity.desc(), Insight.grain_date.desc())).all()
            selected = None
            if insights:
                selected = next((item for item in insights if item.id == selected_insight_id), insights[0])

            insight_cards = [
                {
                    "id": insight.id,
                    "metric_key": insight.metric_key,
                    "metric_label": insight.metric_label,
                    "grain_date": insight.grain_date.isoformat(),
                    "severity": insight.severity,
                    "direction": insight.direction,
                    "actual_value": insight.actual_value,
                    "expected_value": insight.expected_value,
                    "confidence": insight.confidence,
                    "gross_impact": insight.gross_impact,
                    "impact_unit": insight.impact_unit,
                    "summary": insight.narrative_payload["summary"],
                }
                for insight in insights
            ]

            selected_payload = None
            if selected is not None:
                selected_payload = {
                    "id": selected.id,
                    "metric_key": selected.metric_key,
                    "metric_label": selected.metric_label,
                    "grain_date": selected.grain_date.isoformat(),
                    "severity": selected.severity,
                    "direction": selected.direction,
                    "actual_value": selected.actual_value,
                    "expected_value": selected.expected_value,
                    "lower_bound": selected.lower_bound,
                    "upper_bound": selected.upper_bound,
                    "anomaly_score": selected.anomaly_score,
                    "confidence": selected.confidence,
                    "gross_impact": selected.gross_impact,
                    "impact_unit": selected.impact_unit,
                    "baseline_method": selected.baseline_method,
                    "narrative": selected.narrative_payload,
                    "drivers": [
                        {
                            "rank": driver.rank,
                            "dimension_name": driver.dimension_name,
                            "slice_value": driver.slice_value,
                            "contribution_value": driver.contribution_value,
                            "contribution_pct": driver.contribution_pct,
                            "actual_value": driver.actual_value,
                            "expected_value": driver.expected_value,
                            "filter_json": driver.filter_json,
                        }
                        for driver in sorted(selected.drivers, key=lambda item: item.rank)
                    ],
                    "recommendations": [self._serialize_recommendation(item) for item in selected.recommendations],
                    "chart": self._chart_payload(selected.metric_key, selected.grain_date),
                    "evidence_snapshot": selected.evidence_snapshot,
                }

            history = []
            recommendations = session.scalars(select(ActionRecommendation).order_by(ActionRecommendation.created_at.desc())).all()
            for recommendation in recommendations:
                history.append(
                    {
                        "recommendation_id": recommendation.id,
                        "insight_id": recommendation.insight_id,
                        "title": recommendation.title,
                        "action_type": recommendation.action_type,
                        "approval_status": recommendation.approval_status,
                        "expected_impact_value": recommendation.expected_impact_value,
                        "expected_impact_unit": recommendation.expected_impact_unit,
                        "observed_impact_value": recommendation.outcomes[0].observed_impact_value if recommendation.outcomes else None,
                        "observed_impact_unit": recommendation.outcomes[0].observed_impact_unit if recommendation.outcomes else None,
                    }
                )

            effectiveness = session.scalars(
                select(ActionEffectiveness).order_by(ActionEffectiveness.running_effectiveness_score.desc())
            ).all()
            effectiveness_payload = [
                {
                    "action_type": item.action_type,
                    "recommendations_count": item.recommendations_count,
                    "approvals_count": item.approvals_count,
                    "outcomes_count": item.outcomes_count,
                    "running_effectiveness_score": item.running_effectiveness_score,
                }
                for item in effectiveness
            ]

        return {
            "insights": insight_cards,
            "selected_insight": selected_payload,
            "action_history": history,
            "effectiveness": effectiveness_payload,
        }

    def approve_recommendation(self, recommendation_id: int, actor: str, notes: str = "") -> dict:
        with session_scope() as session:
            recommendation = session.get(ActionRecommendation, recommendation_id)
            if recommendation is None:
                raise KeyError(f"Recommendation {recommendation_id} not found")
            recommendation.approval_status = "approved"
            session.add(ActionDecision(recommendation_id=recommendation_id, decision="approved", actor=actor, notes=notes))
            effectiveness = self._ensure_effectiveness_row(session, recommendation.action_type)
            effectiveness.approvals_count += 1
            session.flush()
            return self._serialize_recommendation(recommendation)

    def decline_recommendation(self, recommendation_id: int, actor: str, notes: str = "") -> dict:
        with session_scope() as session:
            recommendation = session.get(ActionRecommendation, recommendation_id)
            if recommendation is None:
                raise KeyError(f"Recommendation {recommendation_id} not found")
            recommendation.approval_status = "declined"
            session.add(ActionDecision(recommendation_id=recommendation_id, decision="declined", actor=actor, notes=notes))
            session.flush()
            return self._serialize_recommendation(recommendation)

    def approved_actions_for_injection(self) -> list[ApprovedAction]:
        with session_scope() as session:
            recommendations = session.scalars(
                select(ActionRecommendation).where(
                    ActionRecommendation.approval_status == "approved",
                    ActionRecommendation.simulation_applied_at.is_(None),
                )
            ).all()
            approved_actions = []
            for item in recommendations:
                approved_actions.append(
                    ApprovedAction(
                        recommendation_id=item.id,
                        action_type=item.action_type,
                        target_metric=item.rationale.get("outcome_metric", session.get(Insight, item.insight_id).metric_key),
                        benefit_direction=item.benefit_direction,
                        filters=item.driver_filters,
                    )
                )
            return approved_actions

    def record_outcomes(self, impact_summary: dict[int, dict], observation_end_date: date, window_days: int) -> dict[str, int]:
        recorded = 0
        with session_scope() as session:
            for recommendation_id, summary in impact_summary.items():
                recommendation = session.get(ActionRecommendation, recommendation_id)
                if recommendation is None or recommendation.simulation_applied_at is not None:
                    continue
                observed_value = float(summary["observed_impact_value"])
                session.add(
                    ActionOutcome(
                        recommendation_id=recommendation_id,
                        observed_impact_value=observed_value,
                        observed_impact_unit=recommendation.expected_impact_unit,
                        measurement_window_days=window_days,
                        observation_end_date=observation_end_date,
                        details={"injection_summary": summary},
                    )
                )
                recommendation.approval_status = "implemented"
                recommendation.simulation_applied_at = utcnow()
                effectiveness = self._ensure_effectiveness_row(session, recommendation.action_type)
                effectiveness.outcomes_count += 1
                score = effectiveness_score(recommendation.expected_impact_value, observed_value)
                effectiveness.total_effectiveness_score += score
                effectiveness.running_effectiveness_score = effectiveness.total_effectiveness_score / max(
                    effectiveness.outcomes_count, 1
                )
                effectiveness.last_observed_at = utcnow()
                recorded += 1
        return {"recorded_outcomes": recorded}
