import pytest
from datetime import timedelta, datetime, timezone
import jwt
from jwt.exceptions import PyJWTError as JWTError
from fastapi import HTTPException, status
from fastapi.security import SecurityScopes
from unittest import mock

from market_ai.security.auth import (
    verify_password,
    get_password_hash,
    generate_jwt_token,
    verify_scopes,
    SECRET_KEY,
    ALGORITHM,
    TokenData
)
from market_ai.db.models import User

def test_password_hashing_and_verification():
    """Verify passwords are secure-hashed and validated correctly."""
    password = "SuperSecurePassword123!"
    hashed = get_password_hash(password)
    assert hashed != password
    assert verify_password(password, hashed) is True
    assert verify_password("wrong_password", hashed) is False

def test_generate_jwt_token():
    """Verify generate_jwt_token produces a decodeable signed token."""
    payload = {"sub": "abhis_user", "scopes": ["admin"]}
    token = generate_jwt_token(payload, expires_delta=timedelta(minutes=5))
    assert isinstance(token, str)
    
    decoded = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    assert decoded["sub"] == "abhis_user"
    assert decoded["scopes"] == ["admin"]
    assert "exp" in decoded

def test_token_expiration_behavior():
    """Verify that expired tokens fail signature validation checks."""
    payload = {"sub": "expired_user", "scopes": ["user"]}
    # Generate a token that expired 5 minutes ago
    token = generate_jwt_token(payload, expires_delta=timedelta(minutes=-5))
    
    with pytest.raises(JWTError):
        jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])

@pytest.mark.asyncio
async def test_verify_scopes_dependency():
    """Verify that verify_scopes dependency factory enforces role permissions correctly."""
    # We bypass local dev mode by mocking get_settings app_env to "production"
    with mock.patch("market_ai.security.auth.settings") as mock_settings:
        mock_settings.app_env = "production"
        
        # Admin user
        admin_user = User(id=1, username="admin_guy", role="admin", is_active=True)
        # Standard user
        standard_user = User(id=2, username="regular_joe", role="user", is_active=True)
        # Read-only user
        ro_user = User(id=3, username="viewer_bob", role="read-only", is_active=True)
        
        # 1. Test Admin accessing Admin-scoped endpoint
        admin_dep = verify_scopes(required_scopes=["admin"])
        security_scopes = SecurityScopes(scopes=["admin"])
        
        result_admin = await admin_dep(security_scopes, user=admin_user)
        assert result_admin is admin_user
        
        # 2. Test Standard User accessing Admin-scoped endpoint (should fail)
        with pytest.raises(HTTPException) as exc_info:
            await admin_dep(security_scopes, user=standard_user)
        assert exc_info.value.status_code == status.HTTP_403_FORBIDDEN
        assert "Not enough permissions" in exc_info.value.detail
        
        # 3. Test Admin accessing User-scoped endpoint (should succeed via inheritance)
        user_dep = verify_scopes(required_scopes=["user"])
        result_user = await user_dep(security_scopes, user=admin_user)
        assert result_user is admin_user
        
        # 4. Test Read-only User accessing User-scoped endpoint (should fail)
        with pytest.raises(HTTPException) as exc_info:
            await user_dep(security_scopes, user=ro_user)
        assert exc_info.value.status_code == status.HTTP_403_FORBIDDEN
        
        # 5. Test Standard User accessing Read-only-scoped endpoint (should succeed via inheritance)
        ro_dep = verify_scopes(required_scopes=["read-only"])
        result_ro = await ro_dep(security_scopes, user=standard_user)
        assert result_ro is standard_user
