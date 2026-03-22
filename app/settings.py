from __future__ import annotations

from datetime import date
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    database_url: str = "sqlite+pysqlite:///./agentic_analytics.db"
    raw_database_url: str = "sqlite:///./agentic_analytics.db"
    app_base_url: str = "http://localhost:8000"
    auto_refresh_seconds: int = 60
    demo_anchor_date: date = date(2026, 3, 18)
    history_days: int = 120
    semantic_model_path: Path = Field(default=BASE_DIR / "dbt" / "models" / "semantic" / "semantic_models.yml")
    seed_path: Path = Field(default=BASE_DIR / "dbt" / "seeds" / "raw_daily_commerce.csv")
    dbt_project_dir: Path = Field(default=BASE_DIR / "dbt")
    action_playbook_path: Path = Field(default=BASE_DIR / "config" / "action_playbook.yml")
    monitor_lookback_days: int = 21

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()

