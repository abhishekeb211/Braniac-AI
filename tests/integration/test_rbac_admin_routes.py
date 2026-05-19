from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest


def _make_mock_session() -> AsyncMock:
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
    yield _make_mock_session()


@pytest.fixture(scope="function")
async def non_admin_client():
    from httpx import ASGITransport, AsyncClient

    from market_ai.db.models import User
    from market_ai.db.session import get_db
    from market_ai.security.auth import get_current_user
    from services.api.main import app

    async def _override_get_current_user():
        return User(id=2, username="test_user", role="user", is_active=True)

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


@pytest.mark.asyncio
async def test_non_admin_cannot_train_model(non_admin_client):
    resp = await non_admin_client.post(
        "/api/v1/models/train",
        json={"symbol": "AAPL", "model_family": "lgbm", "n_trials": 0, "n_splits": 2},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_non_admin_cannot_update_model_status(non_admin_client):
    resp = await non_admin_client.post(
        "/api/v1/models/ensemble_v1_equity/status",
        json={"status": "approved", "dataset_version": "v1.0", "comments": "test"},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_non_admin_cannot_promote_model(non_admin_client):
    resp = await non_admin_client.post(
        "/api/v1/models/ensemble_v1_equity/promote",
        json={"is_champion": True, "dataset_version": "v1.0", "comments": "test"},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_non_admin_cannot_transition_governance(non_admin_client):
    resp = await non_admin_client.put(
        "/api/v1/governance/requests/1/status",
        json={"status": "approved", "comments": "test"},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_non_admin_cannot_generate_daily_report(non_admin_client):
    resp = await non_admin_client.post("/api/v1/reports/daily/generate")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_non_admin_cannot_run_backtest(non_admin_client):
    resp = await non_admin_client.post(
        "/api/v1/backtest/run",
        json={"symbol": "AAPL", "model_family": "lgbm", "n_splits": 2, "min_train_size": 100},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_non_admin_cannot_apply_corporate_actions(non_admin_client):
    resp = await non_admin_client.post("/api/v1/system/actions/1/apply")
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_non_admin_cannot_rollback_corporate_actions(non_admin_client):
    resp = await non_admin_client.post("/api/v1/system/actions/rollback/1")
    assert resp.status_code == 403
