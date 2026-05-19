import os
from market_ai.security.ssl_verifier import verify_ssl_config

def test_verify_ssl_config_returns_true():
    """Verify that verify_ssl_config successfully validates local cert files."""
    assert verify_ssl_config() is True

def test_nginx_security_hardening():
    """Verify Nginx configurations parse correctly and enforce hardened values."""
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    conf_path = os.path.join(base_dir, "services", "nginx", "nginx.conf")
    
    assert os.path.exists(conf_path), f"nginx.conf not found at {conf_path}"
    
    with open(conf_path, "r", encoding="utf-8") as f:
        conf_content = f.read()
        
    # 1. Assert server_tokens is off
    assert "server_tokens off;" in conf_content, "server_tokens must be turned off for security"
    
    # 2. Assert Strict-Transport-Security (HSTS) is present
    assert "Strict-Transport-Security" in conf_content, "HSTS header must be added"
    assert "max-age=31536000" in conf_content
    
    # 3. Assert Content-Security-Policy is present
    assert "Content-Security-Policy" in conf_content, "CSP header must be configured"
    
    # 4. Assert X-Frame-Options is DENY
    assert 'X-Frame-Options "DENY"' in conf_content or "X-Frame-Options 'DENY'" in conf_content or "X-Frame-Options \"DENY\"" in conf_content
    
    # 5. Assert TLS Protocols are limited to TLSv1.2 and TLSv1.3
    assert "ssl_protocols TLSv1.2 TLSv1.3;" in conf_content
