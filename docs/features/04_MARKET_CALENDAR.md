# Feature 04: Market Calendar Engine (Deep Specification)

Status: reference
Owner: platform engineering
Audience: engineering and product stakeholders
Last reviewed: 2026-05-19
Document class: reference


## Overview

The Market Calendar Engine ensures that StockAI's data ingestion, indicator computation, and signal generation tasks only execute on valid trading days. It maintains holiday tables for **NSE, BSE, NYSE, and NASDAQ**, detects half-day sessions, and prevents wasteful or incorrect ingestion on non-trading days.

All timestamps in the system follow a strict **dual-timestamp model**: the source exchange timestamp is stored separately from the system fetch timestamp, and all data is normalized to UTC internally while displayed in local exchange time on the dashboard.

---

## Architecture & Data Flow

```mermaid
graph TD
    BEAT[Celery Beat Scheduler] -->|Checks calendar| CAL{Market Calendar Engine}
    CAL -->|Trading Day| INGEST[Trigger Ingestion Task]
    CAL -->|Holiday/Weekend| SKIP[Skip Task]
    INGEST -->|UTC Timestamp| DB[(market_data)]
    DB -->|Display| DASH[Dashboard - Local Time]
```

---

## Detailed Configuration Specifications

### Supported Exchanges & Market Hours

| Exchange | Timezone | Open (Local) | Close (Local) | UTC Offset |
|---|---|---|---|---|
| NSE / BSE | `Asia/Kolkata` | 09:15 | 15:30 | +05:30 |
| NYSE / NASDAQ | `America/New_York` | 09:30 | 16:00 | -04:00 (EDT) / -05:00 (EST) |

*Note: The engine automatically handles Daylight Saving Time (DST) transitions for US markets via the `pytz` library.*

### Holiday JSON Structure

Holidays are stored internally (or fetched from an API) and cached.

```json
{
  "exchange": "NSE",
  "year": 2026,
  "holidays": [
    {"date": "2026-01-26", "name": "Republic Day", "type": "full"},
    {"date": "2026-03-03", "name": "Mahashivratri", "type": "full"},
    {"date": "2026-11-08", "name": "Diwali Muhurat", "type": "special", "open": "18:15", "close": "19:15"}
  ]
}
```

---

## Code-Level Implementation Details

### Source File: `market_ai/data/calendar.py`

```python
import pytz
from datetime import datetime, date, time
import pandas_market_calendars as mcal

class MarketCalendarEngine:
    def __init__(self):
        # Initialize pandas_market_calendars instances
        self.nyse = mcal.get_calendar('NYSE')
        self.nse = mcal.get_calendar('BSE') # BSE/NSE share identical calendars
        
    def is_trading_day(self, exchange: str, check_date: date) -> bool:
        """Determines if the given date is a valid trading session."""
        cal = self.nyse if exchange in ('NYSE', 'NASDAQ') else self.nse
        
        # Get valid days for a narrow window around check_date
        valid_days = cal.valid_days(start_date=check_date, end_date=check_date)
        return len(valid_days) > 0

    def normalize_to_utc(self, dt: datetime, exchange_tz: str) -> datetime:
        """Converts naive local time to aware UTC."""
        local_tz = pytz.timezone(exchange_tz)
        if dt.tzinfo is None:
            local_dt = local_tz.localize(dt)
        else:
            local_dt = dt
        return local_dt.astimezone(pytz.utc)

    def is_market_open_now(self, exchange: str) -> bool:
        """Real-time check if market is currently transacting."""
        cal = self.nyse if exchange in ('NYSE', 'NASDAQ') else self.nse
        now_utc = datetime.now(pytz.utc)
        
        # This handles holidays, weekends, and intraday hours automatically
        schedule = cal.schedule(start_date=now_utc.date(), end_date=now_utc.date())
        if schedule.empty:
            return False
            
        market_open = schedule.iloc[0]['market_open']
        market_close = schedule.iloc[0]['market_close']
        
        return market_open <= now_utc <= market_close
```

### Celery Beat Integration Example

```python
# services/worker/tasks/ingestion.py
@celery_app.task
def ingest_india_eod():
    engine = MarketCalendarEngine()
    today = datetime.now(pytz.timezone('Asia/Kolkata')).date()
    
    if not engine.is_trading_day('NSE', today):
        logger.info(f"Skipping India EOD ingestion. {today} is a holiday or weekend.")
        return {"status": "skipped", "reason": "holiday"}
        
    # Proceed with ingestion...
```

---

## UI / UX Design Specifications

### Dashboard Market Status Widget

The UI must immediately inform the user of the market's current operating status to contextualize incoming data.

### Design Tokens

| State | Hex Color | Text |
|---|---|---|
| Open | `#10b981` (Green) | "MARKET OPEN" |
| Closed | `#ef4444` (Red) | "MARKET CLOSED" |
| Pre/Post | `#f59e0b` (Amber) | "PRE-MARKET" / "POST-MARKET" |
| Holiday | `#64748b` (Slate) | "HOLIDAY" |

### User Interaction Flow

1. **Navbar Display:** A small, pill-shaped badge resides in the top navigation bar.
2. **Polling:** The frontend polls `/api/v1/system/market-status` every 60 seconds.
3. **Tooltip:** Hovering over the badge displays detailed text: e.g., *"NSE closes in 2h 15m"* or *"NYSE opens tomorrow at 09:30 EST"*.
4. **Chart Timestamps:** The lightweight charting library reads the raw UTC timestamps from the API but uses `Intl.DateTimeFormat` to explicitly render labels in the user's local browser timezone, preventing temporal confusion.

---

## Continuous Improvement & Future Roadmap

### Technical Debt & Optimization

1. **Intraday Scheduling:** Currently, Celery Beat fires at static UTC times (e.g., 10:30 UTC for India EOD). If a special trading session occurs (like Diwali Muhurat trading in the evening), the static schedule misses it. **Improvement:** Implement dynamic task scheduling where the worker generates the next day's task execution times based on the calendar's exact `market_close` value.
2. **Crypto "24/7" Calendar:** Crypto markets never close, but they do experience exchange maintenance windows. **Improvement:** Integrate an exchange-status API (e.g., Binance System Status) to pause crypto ingestion during maintenance events, rather than treating it as a blind 24/7 loop that fills logs with timeout errors.

### UI/UX Roadmap

1. **Economic Calendar Widget:** Expand the Market Calendar Engine to ingest and display macro-economic events (e.g., Fed Rate Decisions, CPI release times) directly on the chart X-axis, allowing users to visually correlate price volatility with scheduled economic data releases.
