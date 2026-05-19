import pytest
import json
import logging
from unittest import mock
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from market_ai.security.audit_logger import log_audit_event
from market_ai.db.models import AuditLog, User

@pytest.mark.asyncio
async def test_log_audit_event_success_with_resolved_user():
    """Verify log_audit_event resolves the user, structures stdout JSON, and persists to DB."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    
    # Mock user lookup returning a valid User object
    mock_user = User(id=42, username="audit_actor", role="admin")
    mock_result = mock.MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_user
    mock_db.execute.return_value = mock_result
    
    # Configure custom capture handler on audit logger
    audit_logger = logging.getLogger("market_ai.audit")
    old_level = audit_logger.level
    audit_logger.setLevel(logging.INFO)
    captured_logs = []
    
    class CaptureHandler(logging.Handler):
        def emit(self, record):
            captured_logs.append(record.getMessage())
            
    handler = CaptureHandler()
    audit_logger.addHandler(handler)
    
    try:
        await log_audit_event(
            db=mock_db,
            actor="audit_actor",
            action="promote_setup",
            resource_id="setup_5_ema_v1",
            ip_address="192.168.1.50",
            severity="WARNING"
        )
        
        # 1. Assert DB operations
        mock_db.execute.assert_called_once()  # Queried user
        mock_db.add.assert_called_once()      # Added AuditLog model
        mock_db.commit.assert_called_once()   # Committed changes
        
        # Verify stored model fields
        added_model = mock_db.add.call_args[0][0]
        assert isinstance(added_model, AuditLog)
        assert added_model.user_id == 42
        assert added_model.action == "promote_setup"
        assert added_model.entity_id == "setup_5_ema_v1"
        assert added_model.ip_addr == "192.168.1.50"
        assert added_model.payload["severity"] == "WARNING"
        
        # 2. Assert Structured Stream logging output
        assert len(captured_logs) > 0
        audit_msg = [log for log in captured_logs if "AUDIT_RECORD:" in log][0]
        json_str = audit_msg.replace("AUDIT_RECORD:", "")
        log_data = json.loads(json_str)
        
        assert log_data["severity"] == "WARNING"
        assert log_data["actor"] == "audit_actor"
        assert log_data["action"] == "promote_setup"
        assert log_data["resource_id"] == "setup_5_ema_v1"
        assert log_data["ip_address"] == "192.168.1.50"
        assert "timestamp" in log_data
        
    finally:
        audit_logger.setLevel(old_level)
        audit_logger.removeHandler(handler)

@pytest.mark.asyncio
async def test_log_audit_event_when_actor_resolves_to_none():
    """Verify log_audit_event handles unknown actors safely."""
    mock_db = mock.AsyncMock(spec=AsyncSession)
    
    # Mock user lookup returning None
    mock_result = mock.MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db.execute.return_value = mock_result
    
    await log_audit_event(
        db=mock_db,
        actor="unknown_actor",
        action="unauthorized_login_attempt",
        resource_id="login_portal",
        ip_address="10.0.0.99",
        severity="CRITICAL"
    )
    
    # Assert DB operations
    mock_db.execute.assert_called_once()
    mock_db.add.assert_called_once()
    mock_db.commit.assert_called_once()
    
    added_model = mock_db.add.call_args[0][0]
    assert added_model.user_id is None
    assert added_model.action == "unauthorized_login_attempt"
    assert added_model.entity_id == "login_portal"
    assert added_model.ip_addr == "10.0.0.99"
