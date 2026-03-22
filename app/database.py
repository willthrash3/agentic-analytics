from __future__ import annotations

from contextlib import contextmanager
from functools import lru_cache
from typing import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.settings import get_settings


class Base(DeclarativeBase):
    pass


@lru_cache(maxsize=1)
def get_engine():
    return create_engine(get_settings().database_url, future=True)


@lru_cache(maxsize=1)
def get_session_maker():
    return sessionmaker(bind=get_engine(), autoflush=False, expire_on_commit=False, future=True)


def init_db(drop_existing: bool = False) -> None:
    from app.models import ActionDecision, ActionEffectiveness, ActionOutcome, ActionRecommendation, Insight, InsightDriver

    _ = (Insight, InsightDriver, ActionRecommendation, ActionDecision, ActionOutcome, ActionEffectiveness)
    if drop_existing:
        Base.metadata.drop_all(get_engine())
    Base.metadata.create_all(get_engine())


@contextmanager
def session_scope() -> Iterator[Session]:
    session = get_session_maker()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

