import pytest
from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock, MagicMock, patch

from market_ai.db.models import HumanApproval, User


@pytest.fixture
def mock_admin_user():
    user = User(
        id=1,
        username="admin_reviewer",
        email="admin@stockai.com",
        role="admin",
        is_active=True,
    )
    return user


class MockAsyncSession:
    def __init__(self, execute_return_value=None):
        self._execute_return_value = execute_return_value

    def add(self, instance):
        pass

    async def commit(self):
        pass

    async def refresh(self, instance):
        pass

    async def execute(self, statement, *args, **kwargs):
        return self._execute_return_value


@pytest.mark.asyncio
async def test_create_and_transition_governance_flow(mock_admin_user):
    # 1. Mock DB Execution for Create using lightweight native async class
    mock_db = MockAsyncSession()

    # Stubbing router deps
    from services.api.main import app
    from market_ai.db.session import get_db
    from market_ai.security.auth import get_current_user

    app.dependency_overrides[get_db] = lambda: mock_db
    app.dependency_overrides[get_current_user] = lambda: mock_admin_user

    # Initialize Async Client
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as ac:
        # Step A: Submit invalid item type (should error)
        res = await ac.post(
            "/api/v1/governance/requests",
            json={"item_type": "invalid_type", "item_identifier": "XYZ", "payload": {}}
        )
        assert res.status_code == 400
        assert "Invalid item_type" in res.json()["detail"]

        # Step B: Submit valid setup_template creation request
        res = await ac.post(
            "/api/v1/governance/requests",
            json={"item_type": "setup_template", "item_identifier": "rsi_oversold_v2", "payload": {"oversold": 25}}
        )
        assert res.status_code == 201
        data = res.json()
        assert data["status"] == "success"
        assert data["item_type"] == "setup_template"
        assert data["lifecycle_status"] == "draft"

        # Step C: Transition State along state machine (e.g. from draft to approved)
        mock_approval_row = HumanApproval(
            id=42,
            item_type="setup_template",
            item_identifier="rsi_oversold_v2",
            status="draft",
            requested_by="admin_reviewer",
            payload={"oversold": 25}
        )
        
        mock_scalar = MagicMock()
        mock_scalar.scalar_one_or_none.return_value = mock_approval_row
        mock_db._execute_return_value = mock_scalar

        transition_payload = {"status": "approved", "comments": "RSI oversold parameter verified in backtests"}
        res_transition = await ac.put(
            "/api/v1/governance/requests/42/status",
            json=transition_payload
        )
        assert res_transition.status_code == 200
        trans_data = res_transition.json()
        assert trans_data["id"] == 42
        assert trans_data["previous_status"] == "draft"
        assert trans_data["current_status"] == "approved"
        assert trans_data["reviewed_by"] in ("admin_reviewer", "dev_admin", "admin")

    # Reset overrides
    app.dependency_overrides.clear()
