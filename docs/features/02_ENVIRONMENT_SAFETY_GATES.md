# Feature 02: Environment & Safety Gates (Deep Specification)

Status: reference
Owner: platform engineering
Audience: engineering and product stakeholders
Last reviewed: 2026-05-19
Document class: reference


## Overview

StockAI uses a **Pydantic-powered configuration system** that loads all environment variables from `.env`, validates types and constraints at startup, and enforces hard-coded safety gates that prevent real-money trading and automatic order placement. If any safety gate is violated, the application immediately raises a `ValueError` and halts execution — there is no override mechanism.

---

## Architecture & Data Flow

```mermaid
graph LR
    ENV[".env File"] -->|Loaded at boot| PS["Pydantic Settings"]
    PS -->|field_validator| SG{"Safety Gate Validators"}
    SG -->|PASS| APP["Application Boot"]
    SG -->|FAIL: ValueError| HALT["Immediate Halt"]
    APP -->|Runtime check| VSG["validate_safety_gates()"]
    VSG -->|PASS| RUN["Normal Operation"]
    VSG -->|FAIL| CRASH["Crash with Error"]
```

---

## Detailed Configuration Specifications

### Core Environment Schema

```env
# Example .env layout
APP_ENV=local
API_PORT=8000

# Safety Gates (MUST BE FALSE IN MVP)
ENABLE_REAL_MONEY_TRADING=false
ENABLE_AUTO_ORDER=false
ENABLE_PAPER_TRADING=true

# Database
POSTGRES_USER=stockai
POSTGRES_PASSWORD=stockai_secret
POSTGRES_DB=stockai_db
POSTGRES_HOST=postgres
POSTGRES_PORT=5432

# External API Keys (Optional based on data sources used)
ALPHA_VANTAGE_API_KEY=YOUR_KEY
FRED_API_KEY=YOUR_KEY
```

---

## Code-Level Implementation Details

### Source File: `config/settings.py`

The system relies on Pydantic `BaseSettings` for strict type enforcement and pre-initialization validation.

```python
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, field_validator
from functools import lru_cache

class Settings(BaseSettings):
    app_env: str = Field(default="local")
    
    # Safety Gates
    enable_paper_trading: bool = Field(default=True)
    enable_real_money_trading: bool = Field(default=False)
    enable_auto_order: bool = Field(default=False)

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @field_validator("enable_real_money_trading", mode="before")
    def block_real_money(cls, v: Any) -> bool:
        """CRITICAL: Hard-blocks any attempt to enable real money trading."""
        # Convert string representations of true to boolean
        if str(v).lower() in ("true", "1", "yes", "t"):
            raise ValueError("CRITICAL SAFETY VIOLATION: ENABLE_REAL_MONEY_TRADING cannot be set to true. Platform is restricted to paper trading.")
        return False

    @field_validator("enable_auto_order", mode="before")
    def block_auto_order(cls, v: Any) -> bool:
        if str(v).lower() in ("true", "1", "yes", "t"):
            raise ValueError("CRITICAL SAFETY VIOLATION: ENABLE_AUTO_ORDER cannot be set to true.")
        return False

@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    # Secondary runtime double-check
    if settings.enable_real_money_trading or settings.enable_auto_order:
        raise ValueError("CRITICAL SAFETY VIOLATION detected at runtime.")
    return settings
```

### Example Output: Boot Sequence Failure

If a developer mistakenly sets `ENABLE_REAL_MONEY_TRADING=true` in `.env`:

```bash
> docker compose up api
stockai_api | INFO:     Loading configuration...
stockai_api | pydantic_core._pydantic_core.ValidationError: 1 validation error for Settings
stockai_api | enable_real_money_trading
stockai_api |   Value error, CRITICAL SAFETY VIOLATION: ENABLE_REAL_MONEY_TRADING cannot be set to true. [type=value_error, input_value='true', input_type=str]
stockai_api exited with code 1
```

---

## API & Data Contracts

### Endpoint: `GET /api/v1/system/info`

Exposes the current environment status to the frontend. Note that secrets and API keys are strictly omitted.

**Response Payload (JSON):**
```json
{
  "app_name": "StockAI Platform",
  "version": "1.0.0",
  "environment": "local",
  "safety_gates": {
    "paper_trading_enabled": true,
    "real_money_trading_blocked": true,
    "auto_order_blocked": true
  },
  "timezone": "Asia/Kolkata"
}
```

---

## UI / UX Design Specifications

### System Operations Panel (`#systemView`)

The safety gates must be visibly confirmed to the user on the System Operations dashboard.

### Design Tokens

| Token | Hex / Value | Purpose |
|---|---|---|
| `--gate-secure-bg` | `rgba(16, 185, 129, 0.1)` | Subtle green background for secured gates |
| `--gate-secure-border`| `rgba(16, 185, 129, 0.4)` | Green border |
| `--gate-icon-color` | `#34d399` | Icon color for locked safety gate (Lock Icon) |

### User Interaction Flow
1. **On Load:** Frontend fetches `/api/v1/system/info`.
2. **Rendering:** The "Safety & Compliance" widget renders a list of gates.
3. **Visual State:** 
    - `Real Money Trading: BLOCKED` (Displays a green lock icon `🔒`, utilizing `--gate-secure-bg`).
    - `Auto Order Execution: BLOCKED` (Displays a green lock icon `🔒`).
    - `Paper Trading: ACTIVE` (Displays a blue toggle icon).
4. **UX Detail:** Hovering over the `BLOCKED` badge triggers a tooltip: *"Hard-coded safety constraint. Requires source code modification to bypass."*

---

## Continuous Improvement & Future Roadmap

### Technical Debt & Optimization

1. **Dynamic Configuration Reloading:** Currently, `.env` changes require a full container restart because `get_settings()` uses `lru_cache()`. **Improvement:** Implement a `SIGHUP` signal handler or an Admin API endpoint `/api/v1/system/reload-config` to clear the LRU cache and re-read the `.env` file without dropping active HTTP connections.
2. **API Key Rotation Tracking:** **Improvement:** Add database tracking for external API keys (e.g., AlphaVantage) to monitor expiration dates and rate-limit exhaustion, triggering a Telegram alert before the key fails.

### UI/UX Roadmap

1. **Environment Badge:** Add a persistent, un-dismissible floating badge in the top right corner of the dashboard stating `[ENV: LOCAL] - PAPER TRADING ONLY`. If `APP_ENV=prod` but real money is blocked, it shows `[ENV: PROD] - SIMULATION MODE`.
