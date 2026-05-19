import pytest
from unittest.mock import AsyncMock, MagicMock
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from services.api.main import app
from market_ai.db.session import get_db
from market_ai.db.models import TradingSetup, AuditLog

@pytest.fixture
def client():
    return TestClient(app)

@pytest.mark.asyncio
async def test_promote_setup_endpoint():
    db_session = MagicMock(spec=AsyncSession)
    db_session.execute = AsyncMock()
    db_session.commit = AsyncMock()
    db_session.add = MagicMock()
    
    # Mock setup lookup
    setup = TradingSetup(id=99, status="detected", asset_id=1)
    result_mock = MagicMock()
    result_mock.scalar_one_or_none.return_value = setup
    db_session.execute.return_value = result_mock
    
    # Override dependency
    app.dependency_overrides[get_db] = lambda: db_session
    
    client = TestClient(app)
    
    payload = {
        "status": "validated",
        "override_reason": "Excellent pattern quality",
        "analyst_id": 42
    }
    
    response = client.post("/api/v1/setups/99/promote", json=payload)
    
    assert response.status_code == 200
    assert response.json()["new_status"] == "validated"
    assert setup.status == "validated"
    assert "Manual Override: Excellent pattern quality" in setup.invalidation_text
    
    # Verify AuditLog addition
    db_session.add.assert_called()
    added_objs = [call.args[0] for call in db_session.add.call_args_list]
    audit = next(obj for obj in added_objs if isinstance(obj, AuditLog))
    assert audit.action == "promote_setup"
    assert audit.user_id == 42
    assert audit.payload["new_status"] == "validated"
    
    app.dependency_overrides.clear()
