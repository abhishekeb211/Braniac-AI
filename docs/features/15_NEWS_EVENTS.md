# Feature 15: News & Event Processing Engine (Deep Specification)

Status: reference
Owner: platform engineering
Audience: engineering and product stakeholders
Last reviewed: 2026-05-19
Document class: reference


## Overview

The News & Event Processing Engine fetches, deduplicates, classifies, and maps news events to asset symbols. It enforces strict **SSRF protection** on all HTTP requests, respects **content rights policies** (storing only metadata unless licensed), and uses a **4-tier source reliability system**. News events are displayed as chart markers and can confirm or contradict technical setups.

---

## Architecture & Data Flow

```mermaid
graph TD
    RSS[RSS Feed URLs] -->|SSRF Guard| FETCH[Secure Fetch]
    FETCH --> DEDUP[MD5 Deduplicator]
    DEDUP --> MAP[Symbol Mapper]
    MAP --> CLASSIFY[Event Classifier]
    CLASSIFY --> SENTIMENT[Sentiment Classifier]
    SENTIMENT --> DB[(news_events)]
    DB --> CHART[Chart Markers]
    DB --> SETUP[Setup Event Risk]
    DB --> SIGNAL[Signal Evidence]
```

---

## Detailed Configuration Specifications

### Source Tiers and Signal Weighting

| Tier | Example Sources | Signal Score Weighting | Use Case |
|---|---|---|---|
| **Tier 1** | SEC Filings, NSE/BSE Corporate Announcements | 100% | High-conviction fundamental triggers |
| **Tier 2** | Bloomberg, Reuters, WSJ | 80% | Context and macro sentiment |
| **Tier 3** | Yahoo Finance, Moneycontrol | 50% | General awareness |
| **Tier 4** | Twitter/X, Reddit, Unofficial Blogs | **0% (Disabled)** | Sentiment only; blocked from generating trades |

### Content Rights Policy Enforcement

To ensure copyright compliance, the database schema enforces what text is stored based on the source's license.

| Policy | `headline` | `summary` | `full_text` |
|---|:---:|:---:|:---:|
| `licensed` | ✅ | ✅ | ✅ |
| `rss_allowed` | ✅ | ✅ | ❌ |
| `metadata_only` | ✅ | ❌ | ❌ |

---

## Code-Level Implementation Details

### Source File: `market_ai/news/processor.py` (SSRF Guard)

Fetching untrusted URLs requires strict Server-Side Request Forgery protection to prevent the app from scanning the internal Docker network or cloud metadata services.

```python
import socket
import urllib.parse
import requests
from typing import Optional

class SSRFGuard:
    def __init__(self, allowlist_domains: list[str]):
        self.allowlist = allowlist_domains
        self.blocked_ips = [
            "127.", "10.", "172.16.", "172.17.", "172.18.", "172.19.", "172.2", "172.3", "192.168.", "169.254."
        ]

    def _is_ip_blocked(self, ip: str) -> bool:
        """Checks if IP is localhost, private, or AWS metadata."""
        return any(ip.startswith(prefix) for prefix in self.blocked_ips)

    def secure_fetch(self, url: str) -> Optional[str]:
        """Safely fetches a URL after DNS resolution and IP validation."""
        parsed = urllib.parse.urlparse(url)
        
        if parsed.hostname not in self.allowlist:
            raise ValueError(f"Domain {parsed.hostname} not in allowlist.")
            
        try:
            # Resolve IP to prevent DNS rebinding attacks
            ip = socket.gethostbyname(parsed.hostname)
        except socket.gaierror:
            return None
            
        if self._is_ip_blocked(ip):
            raise PermissionError(f"Attempted to access restricted IP: {ip}")
            
        # Perform fetch with strict timeout and no redirects
        try:
            response = requests.get(url, timeout=5, allow_redirects=False)
            response.raise_for_status()
            return response.text
        except requests.RequestException:
            return None
```

---

## API & Data Contracts

### Request: `GET /api/v1/news/US_EQ_AAPL`

**Response Payload (JSON):**
```json
{
  "symbol": "US_EQ_AAPL",
  "events": [
    {
      "id": 1042,
      "headline": "Apple announces $110B stock buyback, beats Q2 estimates",
      "source_url": "https://finance.yahoo.com/news/...",
      "source_tier": 3,
      "event_type": "earnings",
      "sentiment": "positive",
      "published_at": "2026-05-02T20:30:00Z"
    }
  ]
}
```

---

## UI / UX Design Specifications

### News Feed & Chart Integration

News acts as both a readable feed and visual context on the chart.

### Design Tokens

| Event Type | Marker Style (Chart) | Tag Style (Feed) |
|---|---|---|
| `earnings` | Gold Circle (`#eab308`) with 'E' | Outline tag, Gold border |
| `dividend` | Purple Circle (`#a855f7`) with 'D' | Outline tag, Purple border |
| `regulatory`| Red Square (`#ef4444`) with '!' | Solid tag, Red background |

### User Interaction Flow
1. **Sidebar Feed:** A scrolling list of news headlines lives in a sidebar next to the chart.
2. **Chart Sync:** Clicking a headline in the sidebar automatically pans the chart to the exact candlestick where that news was published, highlighting the candle.
3. **Marker Click:** Conversely, clicking an 'E' (Earnings) marker directly on the chart opens a modal containing the headline, summary, and a button linking to the original `source_url`.

---

## Continuous Improvement & Future Roadmap

### Technical Debt & Optimization

1. **Deduplication Logic:** Currently, deduplication uses an exact MD5 hash of `title + url`. **Improvement:** Implement SimHash or MinHash to detect semantically similar headlines across different news sources (e.g., Reuters and Bloomberg reporting the exact same event with slightly different wording) to prevent flooding the timeline with duplicate events.
2. **Websocket Streaming:** News currently updates on page load or manual refresh. **Improvement:** Push new headlines to the frontend via WebSockets in real-time as the Celery beat tasks process them.

### UI/UX Roadmap

1. **Impact Heatmap:** Add a visual indicator next to headlines showing the historical average price impact of similar events. (e.g., Next to an 'Earnings Beat' headline, display `Avg Impact: +4.2% over 3 days`).
