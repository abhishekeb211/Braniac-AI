# Feature 22: Notifications & Webhooks (Deep Specification)

Status: reference
Owner: platform engineering
Audience: engineering and product stakeholders
Last reviewed: 2026-05-19
Document class: reference


## Overview

The Notifications & Webhooks engine is responsible for dispatching critical system alerts, high-confidence trading signals, and daily report summaries to external channels. It primarily supports **Telegram** integration and generic **HTTP Webhooks**. The system is designed to be asynchronous, ensuring that slow network requests to third-party APIs do not block core platform execution.

---

## Architecture & Data Flow

```mermaid
graph TD
    EVENT[System Event / Signal] --> DISPATCH[Notification Dispatcher]
    DISPATCH --> |Enqueue Task| REDIS[(Redis Queue)]
    REDIS --> WORKER[Celery Notification Worker]
    
    WORKER --> TELEGRAM[Telegram API]
    WORKER --> WEBHOOK[External Webhook URL]
    
    TELEGRAM --> |Success/Fail| LOG[(audit_logs)]
    WEBHOOK --> |Success/Fail| LOG
    
    WORKER --> |Fail| RETRY{Retry Logic}
    RETRY --> |Max Retries Reached| DEAD[Dead Letter Queue]
```

---

## Detailed Configuration Specifications

### Alert Severity Matrix

| Severity | Alert Type | Delivery Protocol | Retries |
|---|---|---|---|
| `CRITICAL` | DB Down, Drift > 0.20 | Telegram (Immediate) | 5 (Exponential) |
| `HIGH` | 5-Star Signal Generated | Telegram + Webhook | 3 |
| `MEDIUM` | Paper Trade Executed | Telegram (Silent) | 1 |
| `INFO` | Daily Report Ready | Webhook Only | 0 |

---

## Code-Level Implementation Details

### Source File: `market_ai/automation/alerts.py`

```python
import requests
import json
from celery import Task
from celery.exceptions import MaxRetriesExceededError

@celery_app.task(bind=True, max_retries=3, default_retry_delay=5)
def async_dispatch_telegram(self, message: str, silent: bool = False):
    """
    Sends a message via Telegram Bot API with exponential backoff.
    """
    token = settings.telegram_bot_token
    chat_id = settings.telegram_chat_id
    
    if not token or not chat_id:
        logger.warning("Telegram dispatch skipped: Credentials not configured.")
        return

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": message,
        "parse_mode": "MarkdownV2",
        "disable_notification": silent,
        "disable_web_page_preview": True
    }
    
    try:
        response = requests.post(url, json=payload, timeout=5.0)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as exc:
        logger.error(f"Telegram API failed: {exc}")
        try:
            # Exponential backoff: 5s, 10s, 20s
            backoff = self.default_retry_delay * (2 ** self.request.retries)
            self.retry(exc=exc, countdown=backoff)
        except MaxRetriesExceededError:
            logger.critical("Failed to send Telegram alert after 3 retries. Message dropped.")
```

---

## API & Data Contracts

### Request: `POST /api/v1/system/test-webhook` (Admin Only)

**Payload:**
```json
{
  "test_message": "Hello from StockAI",
  "url": "https://webhook.site/your-custom-url"
}
```

**Webhook Delivery Payload Schema (Example: Signal):**
```json
{
  "event": "signal_generated",
  "timestamp": "2026-05-12T14:30:00Z",
  "data": {
    "symbol": "IN_EQ_TCS",
    "direction": "long",
    "confidence": 0.92,
    "entry": 3850.00,
    "targets": [3950.00, 4000.00]
  },
  "meta": {
    "environment": "prod",
    "version": "1.0.0"
  }
}
```

---

## UI / UX Design Specifications

### Notifications Settings Panel (`#systemView` -> Integrations)

Admins configure webhook URLs and Telegram credentials here.

### Design Tokens

| Element | Style |
|---|---|
| **Input Fields** | `background: rgba(0,0,0,0.3); border: 1px solid var(--glass-border); color: #e2e8f0` |
| **Test Button** | `background: #3b82f6; hover: background: #2563eb` |
| **Status Indicator**| `width: 8px; height: 8px; border-radius: 50%` (Green for Connected, Gray for Unconfigured) |

### User Interaction Flow
1. **Configuration:** User pastes their `TELEGRAM_BOT_TOKEN` into a password-masked input field.
2. **Testing:** User clicks "Send Test Message".
3. **Feedback:** A spinner appears on the button. The frontend polls for a success response from the backend. 
4. **Toast:** "Test message sent successfully to Chat ID: 12345678." The status indicator turns green.

---

## Continuous Improvement & Future Roadmap

### Technical Debt & Optimization

1. **Dead Letter Queue (DLQ):** Currently, if a task fails 3 times, it is dropped and logged. **Improvement:** Configure Celery to route permanently failed tasks to a specific Redis list (DLQ). Create an API endpoint to allow admins to view and manually replay dropped messages.
2. **Webhook Signature Validation:** Currently, webhooks are sent as plain JSON. **Improvement:** Implement HMAC-SHA256 signatures in the `X-StockAI-Signature` header, signed with a configurable webhook secret, so receivers can cryptographically verify the payload originated from StockAI.

### UI/UX Roadmap

1. **Notification Routing Rules:** Build a UI to allow users to set fine-grained routing. (e.g., "Send System Errors to Webhook A", "Send Trading Signals to Telegram", "Send Paper Trade Executions to Webhook B").
