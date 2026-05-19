"""
Unit tests for SSRF protection utilities.
"""

import pytest
from unittest.mock import patch, MagicMock

from market_ai.security.ssrf import is_safe_ip, is_safe_url, secure_fetch_rss

def test_is_safe_ip():
    # Public safe IPs
    assert is_safe_ip("8.8.8.8") is True
    assert is_safe_ip("1.1.1.1") is True
    assert is_safe_ip("104.244.42.1") is True
    
    # Loopback / Localhost
    assert is_safe_ip("127.0.0.1") is False
    assert is_safe_ip("::1") is False
    
    # Private networks
    assert is_safe_ip("10.0.0.1") is False
    assert is_safe_ip("172.16.0.10") is False
    assert is_safe_ip("192.168.1.100") is False
    
    # Link local / Cloud metadata
    assert is_safe_ip("169.254.169.254") is False
    assert is_safe_ip("fe80::1") is False
    
    # Invalid IPs
    assert is_safe_ip("not-an-ip") is False
    assert is_safe_ip("999.999.999.999") is False

@patch("socket.getaddrinfo")
def test_is_safe_url_allowlist_and_ips(mock_getaddrinfo):
    # Case 1: Host not in allowlist
    assert is_safe_url("https://malicious.website.com/rss") is False
    
    # Case 2: Safe allowlisted host, resolves to safe IP
    mock_getaddrinfo.return_value = [(2, 1, 0, '', ('8.8.8.8', 443))]
    assert is_safe_url("https://feeds.finance.yahoo.com/rss") is True
    
    # Case 3: Allowlisted host but resolves to loopback IP (DNS rebinding)
    mock_getaddrinfo.return_value = [(2, 1, 0, '', ('127.0.0.1', 443))]
    assert is_safe_url("https://feeds.finance.yahoo.com/rss") is False

@patch("market_ai.security.ssrf.is_safe_url")
@patch("httpx.Client")
def test_secure_fetch_rss_constraints(mock_client, mock_is_safe_url):
    # Setup safe URL
    mock_is_safe_url.return_value = True
    
    # Setup mock stream response
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.headers = {"content-type": "application/xml"}
    mock_response.iter_bytes.return_value = [b"<rss>test content</rss>"]
    
    # Setup mock context managers
    mock_stream_ctx = MagicMock()
    mock_stream_ctx.__enter__.return_value = mock_response
    
    mock_client_instance = MagicMock()
    mock_client_instance.stream.return_value = mock_stream_ctx
    
    mock_client_ctx = MagicMock()
    mock_client_ctx.__enter__.return_value = mock_client_instance
    mock_client.return_value = mock_client_ctx
    
    # Fetch content
    content = secure_fetch_rss("https://feeds.finance.yahoo.com/rss")
    assert content == "<rss>test content</rss>"
    
    # Test payload limit exceeded
    content_large = secure_fetch_rss("https://feeds.finance.yahoo.com/rss", max_bytes=5)
    assert content_large is None # Fails due to size constraint
