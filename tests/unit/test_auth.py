"""
Unit tests for the authentication and authorization module.
"""

from market_ai.security.auth import verify_password, get_password_hash, create_access_token
from jose import jwt
from config.settings import get_settings

settings = get_settings()

def test_password_hashing():
    password = "supersecretpassword123"
    hashed = get_password_hash(password)
    
    assert hashed != password
    assert verify_password(password, hashed) is True
    assert verify_password("wrongpassword", hashed) is False

def test_create_access_token():
    data = {"sub": "testuser", "scopes": ["admin"], "sid": "abc123session"}
    token = create_access_token(data)
    
    assert isinstance(token, str)
    
    payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    assert payload["sub"] == "testuser"
    assert "admin" in payload["scopes"]
    assert payload["sid"] == "abc123session"
    assert "exp" in payload
