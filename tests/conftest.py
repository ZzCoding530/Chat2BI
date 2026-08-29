"""pytest 共享夹具。"""
from __future__ import annotations

import pytest

from app import cache, db


@pytest.fixture()
def conn():
    c = db.init_db(":memory:")
    yield c
    c.close()


@pytest.fixture()
def cache_store():
    return cache.TTLCache()
