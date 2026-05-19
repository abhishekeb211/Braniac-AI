"""
Shared fixtures for integration tests.

Guard strategy
──────────────
``collect_ignore_glob`` in ``tests/conftest.py`` excludes this directory
during automatic collection when asyncpg is absent.

For explicit invocation (e.g. ``pytest tests/integration/``), the
``pytest_ignore_collect`` hook below fires *before* test modules are
imported and returns True to skip any path in this directory when asyncpg
is missing.  This conftest itself is still imported — but it makes NO
module-level project imports (project code is only imported inside the
``client`` fixture body, where asyncpg is guaranteed available).

Mock DB strategy
────────────────
``get_db`` is overridden with an AsyncMock session so no live PostgreSQL
is required.  DB-dependent endpoints return 404 / 422; all assertions accept
those status codes.
"""

from __future__ import annotations

import importlib.util
import pathlib
from unittest.mock import AsyncMock, MagicMock

import pytest

_ASYNCPG_AVAILABLE = importlib.util.find_spec("asyncpg") is not None
_INTEGRATION_DIR = pathlib.Path(__file__).parent


# ── Collection guard ──────────────────────────────────────────────────────────

def pytest_ignore_collect(collection_path, config):
    """Skip all test files in this directory when asyncpg is not installed."""
    if not _ASYNCPG_AVAILABLE:
        try:
            collection_path.relative_to(_INTEGRATION_DIR)
            # Path is inside tests/integration/ — skip it
            return True
        except ValueError:
            pass
    return None


# ── Mock DB helpers ───────────────────────────────────────────────────────────

def _make_mock_session() -> AsyncMock:
    """Return a mock AsyncSession whose execute() always yields empty results."""
    session = AsyncMock()

    scalars_mock = MagicMock()
    scalars_mock.all.return_value = []
    scalars_mock.first.return_value = None
    scalars_mock.one_or_none.return_value = None

    result_mock = MagicMock()
    result_mock.scalars.return_value = scalars_mock
    result_mock.scalar_one_or_none.return_value = None
    result_mock.fetchall.return_value = []
    result_mock.fetchone.return_value = None

    session.execute.return_value = result_mock
    session.scalar.return_value = None
    session.get.return_value = None
    return session


async def _override_get_db():
    """FastAPI dependency override — yields a mock DB session."""
    yield _make_mock_session()


# ── Shared async HTTP client fixture ─────────────────────────────────────────

@pytest.fixture(scope="function")
async def client():
    """
    Async HTTPX test client wired to the FastAPI app via ASGI transport.

    All project imports are deferred here (not at module level) so that
    this conftest loads cleanly even when asyncpg is absent.
    ``get_db`` is overridden with a mock — no live PostgreSQL required.
    """
    # Lazy imports — only reached when asyncpg IS present
    from httpx import AsyncClient, ASGITransport
    from market_ai.db.session import get_db
    from market_ai.db.models import User
    from market_ai.security.auth import get_current_user
    from services.api.main import app

    async def _override_get_current_user():
        return User(id=1, username="test_admin", role="admin", is_active=True)

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_current_user] = _override_get_current_user
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as ac:
            yield ac
    finally:
        app.dependency_overrides.clear()
