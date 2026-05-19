"""
SSRF (Server-Side Request Forgery) protection utility.
Verifies domains and IP addresses to prevent access to internal networks.
"""

from __future__ import annotations

import socket
import ipaddress
import logging
from typing import Optional, Set
from urllib.parse import urlparse

import httpx

logger = logging.getLogger(__name__)

# Canonical approved domains for RSS feeds and official filings
DOMAIN_ALLOWLIST: Set[str] = {
    "feeds.finance.yahoo.com",
    "economictimes.indiatimes.com",
    "www.coindesk.com",
    "coindesk.com",
    "www.sec.gov",
    "sec.gov",
    "bseindia.com",
    "www.bseindia.com",
    "nseindia.com",
    "www.nseindia.com"
}

def is_safe_ip(ip_str: str) -> bool:
    """
    Checks if an IP address is public and safe to access.
    Excludes loopback, private ranges, link-local, and multicast/reserved.
    """
    try:
        ip = ipaddress.ip_address(ip_str)
        # Check loopback
        if ip.is_loopback:
            return False
        # Check private network (RFC 1918)
        if ip.is_private:
            return False
        # Check link-local (e.g. cloud metadata API)
        if ip.is_link_local:
            return False
        # Check multicast/reserved
        if ip.is_multicast or ip.is_reserved:
            return False
        return True
    except ValueError:
        return False

def is_safe_url(url: str, allowlist: Optional[Set[str]] = None) -> bool:
    """
    Validates a URL against SSRF and a domain allowlist.
    Resolves the domain and ensures all IPs are safe.
    """
    parsed = urlparse(url)
    if not parsed.scheme or parsed.scheme not in ("http", "https"):
        logger.warning(f"Unsafe URL scheme in {url}")
        return False

    host = parsed.hostname
    if not host:
        logger.warning(f"No host found in URL {url}")
        return False

    host_lower = host.lower()
    
    # Enforce domain allowlist if specified
    target_allowlist = allowlist if allowlist is not None else DOMAIN_ALLOWLIST
    if host_lower not in target_allowlist:
        logger.warning(f"Host {host} is not in the DOMAIN_ALLOWLIST")
        return False

    # Perform DNS lookup to resolve the hostname to IPs
    try:
        # getaddrinfo returns list of 5-tuples: (family, type, proto, canonname, sockaddr)
        addr_info = socket.getaddrinfo(host_lower, parsed.port or (443 if parsed.scheme == "https" else 80))
        ips = {info[4][0] for info in addr_info}
    except Exception as exc:
        logger.warning(f"DNS resolution failed for {host}: {exc}")
        return False

    # Check each resolved IP address
    for ip in ips:
        if not is_safe_ip(ip):
            logger.warning(f"Blocked dangerous IP address resolved from {host}: {ip}")
            return False

    return True

def secure_fetch_rss(url: str, timeout: float = 5.0, max_bytes: int = 5 * 1024 * 1024) -> Optional[str]:
    """
    Securely fetches the string content of an RSS feed.
    Validates URL via is_safe_url, restricts size, and limits redirect chains.
    """
    if not is_safe_url(url):
        logger.error(f"SSRF Check FAILED for URL: {url}")
        return None

    try:
        # Initialize an HTTPX client with strict redirect controls
        with httpx.Client(
            follow_redirects=True, 
            max_redirects=3,
            timeout=httpx.Timeout(timeout)
        ) as client:
            # Stream the request to allow size limits
            with client.stream("GET", url) as response:
                if response.status_code != 200:
                    logger.warning(f"Failed to fetch RSS: HTTP {response.status_code}")
                    return None

                # Enforce content/MIME type validation (XML/RSS/JSON)
                content_type = response.headers.get("content-type", "").lower()
                # Accept typical RSS formats
                if not any(t in content_type for t in ("xml", "rss", "json", "text/plain")):
                    logger.warning(f"Blocked invalid MIME type: {content_type}")
                    return None

                chunks = []
                bytes_received = 0
                for chunk in response.iter_bytes():
                    bytes_received += len(chunk)
                    if bytes_received > max_bytes:
                        logger.error(f"Response size exceeded max limit of {max_bytes} bytes.")
                        return None
                    chunks.append(chunk)

                # Decode payload
                return b"".join(chunks).decode("utf-8", errors="replace")

    except httpx.HTTPError as exc:
        logger.error(f"HTTP error during secure RSS fetch: {exc}")
    except Exception as exc:
        logger.error(f"Unexpected error during secure RSS fetch: {exc}")

    return None
