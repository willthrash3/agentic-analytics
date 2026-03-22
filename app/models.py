from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import JSON, Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Insight(Base):
    __tablename__ = "insights"
    __table_args__ = (UniqueConstraint("metric_key", "grain_date", name="uq_insight_metric_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    metric_key: Mapped[str] = mapped_column(String(100), index=True)
    metric_label: Mapped[str] = mapped_column(String(200))
    grain_date: Mapped[date] = mapped_column(Date, index=True)
    severity: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(32), default="open")
    direction: Mapped[str] = mapped_column(String(32))
    actual_value: Mapped[float] = mapped_column(Float)
    expected_value: Mapped[float] = mapped_column(Float)
    lower_bound: Mapped[float] = mapped_column(Float)
    upper_bound: Mapped[float] = mapped_column(Float)
    anomaly_score: Mapped[float] = mapped_column(Float)
    confidence: Mapped[float] = mapped_column(Float)
    gross_impact: Mapped[float] = mapped_column(Float)
    impact_unit: Mapped[str] = mapped_column(String(32))
    baseline_method: Mapped[str] = mapped_column(String(64))
    detector_payload: Mapped[dict] = mapped_column(JSON)
    evidence_snapshot: Mapped[dict] = mapped_column(JSON)
    narrative_payload: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    drivers: Mapped[list["InsightDriver"]] = relationship(back_populates="insight", cascade="all, delete-orphan")
    recommendations: Mapped[list["ActionRecommendation"]] = relationship(
        back_populates="insight",
        cascade="all, delete-orphan",
    )


class InsightDriver(Base):
    __tablename__ = "insight_drivers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    insight_id: Mapped[int] = mapped_column(ForeignKey("insights.id"), index=True)
    rank: Mapped[int] = mapped_column(Integer)
    dimension_name: Mapped[str] = mapped_column(String(64))
    slice_value: Mapped[str] = mapped_column(String(128))
    contribution_value: Mapped[float] = mapped_column(Float)
    contribution_pct: Mapped[float] = mapped_column(Float)
    actual_value: Mapped[float] = mapped_column(Float)
    expected_value: Mapped[float] = mapped_column(Float)
    evidence_query: Mapped[dict] = mapped_column(JSON)
    filter_json: Mapped[dict] = mapped_column(JSON)

    insight: Mapped[Insight] = relationship(back_populates="drivers")


class ActionRecommendation(Base):
    __tablename__ = "action_recommendations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    insight_id: Mapped[int] = mapped_column(ForeignKey("insights.id"), index=True)
    action_type: Mapped[str] = mapped_column(String(100), index=True)
    playbook_rule_id: Mapped[str] = mapped_column(String(100))
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    approvals_required: Mapped[list] = mapped_column(JSON)
    approval_status: Mapped[str] = mapped_column(String(32), default="pending")
    source: Mapped[str] = mapped_column(String(32), default="playbook")
    driver_filters: Mapped[dict] = mapped_column(JSON)
    expected_impact_value: Mapped[float] = mapped_column(Float)
    expected_impact_unit: Mapped[str] = mapped_column(String(32))
    benefit_direction: Mapped[str] = mapped_column(String(16))
    rationale: Mapped[dict] = mapped_column(JSON)
    exploratory: Mapped[bool] = mapped_column(default=False)
    simulation_applied_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    insight: Mapped[Insight] = relationship(back_populates="recommendations")
    decisions: Mapped[list["ActionDecision"]] = relationship(back_populates="recommendation", cascade="all, delete-orphan")
    outcomes: Mapped[list["ActionOutcome"]] = relationship(back_populates="recommendation", cascade="all, delete-orphan")


class ActionDecision(Base):
    __tablename__ = "action_decisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    recommendation_id: Mapped[int] = mapped_column(ForeignKey("action_recommendations.id"), index=True)
    decision: Mapped[str] = mapped_column(String(32))
    actor: Mapped[str] = mapped_column(String(100))
    notes: Mapped[str] = mapped_column(Text, default="")
    decided_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    recommendation: Mapped[ActionRecommendation] = relationship(back_populates="decisions")


class ActionOutcome(Base):
    __tablename__ = "action_outcomes"
    __table_args__ = (UniqueConstraint("recommendation_id", name="uq_action_outcome_recommendation"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    recommendation_id: Mapped[int] = mapped_column(ForeignKey("action_recommendations.id"), index=True)
    observed_impact_value: Mapped[float] = mapped_column(Float)
    observed_impact_unit: Mapped[str] = mapped_column(String(32))
    measurement_window_days: Mapped[int] = mapped_column(Integer)
    observation_end_date: Mapped[date] = mapped_column(Date)
    details: Mapped[dict] = mapped_column(JSON)
    recorded_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    recommendation: Mapped[ActionRecommendation] = relationship(back_populates="outcomes")


class ActionEffectiveness(Base):
    __tablename__ = "action_effectiveness"

    action_type: Mapped[str] = mapped_column(String(100), primary_key=True)
    recommendations_count: Mapped[int] = mapped_column(Integer, default=0)
    approvals_count: Mapped[int] = mapped_column(Integer, default=0)
    outcomes_count: Mapped[int] = mapped_column(Integer, default=0)
    total_effectiveness_score: Mapped[float] = mapped_column(Float, default=0.0)
    running_effectiveness_score: Mapped[float] = mapped_column(Float, default=0.0)
    last_observed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
