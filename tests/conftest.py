from __future__ import annotations

import pytest

from app.actions import load_playbook
from app.database import get_engine, get_session_maker
from app.semantic import load_catalog
from app.settings import get_settings


@pytest.fixture(autouse=True)
def clear_caches():
    get_settings.cache_clear()
    get_engine.cache_clear()
    get_session_maker.cache_clear()
    load_catalog.cache_clear()
    load_playbook.cache_clear()
    yield
    get_settings.cache_clear()
    get_engine.cache_clear()
    get_session_maker.cache_clear()
    load_catalog.cache_clear()
    load_playbook.cache_clear()
