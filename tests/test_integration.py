from __future__ import annotations

from datetime import date

import pandas as pd
from sqlalchemy import delete, select

from app.database import get_engine, init_db, session_scope
from app.demo_data import build_initial_seed_frame
from app.models import ActionEffectiveness, ActionRecommendation, Insight
from app.service import AnalyticsService


def test_seeded_demo_generates_multiple_insights(monkeypatch, tmp_path):
    database_path = tmp_path / "agentic_analytics.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{database_path}")

    init_db(drop_existing=True)
    frame = build_initial_seed_frame(anchor_date=date(2026, 3, 18), history_days=120)
    frame["metric_date"] = pd.to_datetime(frame["metric_date"])
    frame.to_sql("fct_daily_commerce", get_engine(), if_exists="replace", index=False)

    result = AnalyticsService().refresh_insights()

    with session_scope() as session:
        insights = session.scalars(select(Insight)).all()
        recommendations = session.scalars(select(ActionRecommendation)).all()

    assert result["created_insights"] >= 3
    assert len(insights) >= 3
    assert len(recommendations) >= 1


def test_refresh_backfills_missing_recommendations(monkeypatch, tmp_path):
    database_path = tmp_path / "agentic_analytics.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{database_path}")

    init_db(drop_existing=True)
    frame = build_initial_seed_frame(anchor_date=date(2026, 3, 18), history_days=120)
    frame["metric_date"] = pd.to_datetime(frame["metric_date"])
    frame.to_sql("fct_daily_commerce", get_engine(), if_exists="replace", index=False)

    service = AnalyticsService()
    service.refresh_insights()

    with session_scope() as session:
        session.execute(delete(ActionRecommendation))
        session.execute(delete(ActionEffectiveness))

    result = service.refresh_insights()

    with session_scope() as session:
        recommendations = session.scalars(select(ActionRecommendation)).all()

    assert result["created_insights"] == 0
    assert len(recommendations) >= 1
