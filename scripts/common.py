from __future__ import annotations

import subprocess
import time

from sqlalchemy import text

from app.database import get_engine
from app.settings import get_settings


def wait_for_database(timeout_seconds: int = 60) -> None:
    deadline = time.time() + timeout_seconds
    last_error = None
    while time.time() < deadline:
        try:
            with get_engine().connect() as connection:
                connection.execute(text("select 1"))
                return
        except Exception as exc:  # pragma: no cover - exercised in container flow
            last_error = exc
            time.sleep(2)
    raise RuntimeError(f"Database did not become ready within {timeout_seconds}s") from last_error


def run_dbt() -> None:
    settings = get_settings()
    common_args = ["--project-dir", str(settings.dbt_project_dir), "--profiles-dir", str(settings.dbt_project_dir)]
    subprocess.run(["dbt", "seed", "--full-refresh", *common_args], check=True)
    subprocess.run(["dbt", "run", *common_args], check=True)

