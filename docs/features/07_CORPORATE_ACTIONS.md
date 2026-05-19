# Feature 07: Corporate Actions Tracker (Deep Specification)

Status: reference
Owner: platform engineering
Audience: engineering and product stakeholders
Last reviewed: 2026-05-19
Document class: reference


## Overview

The Corporate Actions Tracker detects and records stock splits, bonus issues, dividends, rights issues, symbol changes, mergers, delistings, trading halts, suspensions, and spin-offs. When a corporate action is detected, historical price data is **backward-adjusted** to ensure all indicators, patterns, and backtests operate on consistent, adjusted prices.

Until adjustments are applied, the data quality status is set to `adjustment_pending`, which **blocks setup and signal generation** for the affected symbol.

---

## Architecture & Data Flow

```mermaid
graph TD
    DETECT[Corporate Action Detected] --> DB_CA[(corporate_actions Table)]
    DB_CA -->|Pending| DQ[Data Quality = adjustment_pending]
    DQ --> BLOCK[❌ Block Setups & Signals]
    APPLY[Apply Adjustments Script] --> ADJ[Backward Price Adjustment]
    ADJ --> OHLCV[(ohlcv_bars Updated)]
    ADJ --> DQ_CLEAN[Data Quality = clean]
    DQ_CLEAN --> UNBLOCK[✅ Resume Pipeline]
```

---

## Detailed Configuration Specifications

### Supported Adjustment Math

| Action Type | Formula (Historical Data) | Example |
|---|---|---|
| `split` | `price = price / ratio`, `volume = volume * ratio` | 4:1 Split (Ratio 4.0) |
| `bonus` | `price = price / (1 + bonus_ratio)` | 1:1 Bonus (Ratio 1.0) |
| `dividend` | `price = price - amount` | Special cash dividend |

*Note: Regular small dividends are generally ignored unless `auto_adjust=True` is requested from the vendor.*

---

## Code-Level Implementation Details

### Source File: `market_ai/data/actions/adjuster.py`

```python
from sqlalchemy.orm import Session
from sqlalchemy import text
from datetime import date

class CorporateActionAdjuster:
    def __init__(self, db: Session):
        self.db = db

    def apply_split(self, symbol: str, split_date: date, ratio: float) -> int:
        """
        Backward-adjusts prices and volumes for a stock split.
        Uses raw SQL for maximum performance on TimescaleDB hypertables.
        """
        if ratio <= 0:
            raise ValueError("Split ratio must be strictly positive.")

        query = text("""
            UPDATE ohlcv_bars 
            SET 
                open = open / :ratio,
                high = high / :ratio,
                low = low / :ratio,
                close = close / :ratio,
                volume = volume * :ratio
            WHERE internal_symbol = :symbol 
              AND timestamp < :split_date
        """)
        
        result = self.db.execute(query, {
            "ratio": ratio, 
            "symbol": symbol, 
            "split_date": split_date
        })
        self.db.commit()
        
        return result.rowcount

    def apply_dividend(self, symbol: str, ex_date: date, amount: float) -> int:
        """Backward-adjusts prices for a cash dividend."""
        query = text("""
            UPDATE ohlcv_bars 
            SET 
                open = open - :amount,
                high = high - :amount,
                low = low - :amount,
                close = close - :amount
            WHERE internal_symbol = :symbol 
              AND timestamp < :ex_date
        """)
        result = self.db.execute(query, {"amount": amount, "symbol": symbol, "ex_date": ex_date})
        self.db.commit()
        return result.rowcount
```

### Example CLI Execution

```bash
> docker compose exec api python scripts/apply_corporate_actions.py --symbol IN_EQ_RELIANCE

[INFO] Scanning for pending actions for IN_EQ_RELIANCE...
[INFO] Found 1:1 Bonus Issue effective 2026-05-10.
[INFO] Applying adjustment to historical data...
[SUCCESS] Adjusted 1,452 rows in ohlcv_bars.
[INFO] Updating data quality status to CLEAN.
[INFO] Triggering downstream indicator rebuild...
```

---

## API & Data Contracts

### Request: `GET /api/v1/corporate-actions/pending`

**Response Payload (JSON):**
```json
{
  "pending_actions": [
    {
      "id": 142,
      "internal_symbol": "US_EQ_NVDA",
      "action_type": "split",
      "action_date": "2026-06-10",
      "ratio": 10.0,
      "applied": false
    }
  ]
}
```

---

## UI / UX Design Specifications

### Adjustment Pending State

When an asset has an unapplied corporate action, it creates a massive discontinuity in the chart (e.g., price dropping 90% overnight on a 10:1 split), which destroys all technical indicators.

### User Interaction Flow
1. **Chart View:** If `adjustment_pending` is true, a large modal overlays the entire chart area: `backdrop-filter: blur(5px)`.
2. **Modal Content:** "Action Required: Pending Stock Split (10:1) detected. Chart rendering and signal generation are paused until historical data is adjusted."
3. **Admin Action:** An "Apply Adjustment Now" button is available (only to `admin` roles).
4. **Loading State:** Clicking it shows a progress spinner.
5. **Success:** Chart reloads seamlessly with the newly adjusted prices, and all technical indicators (which are recalculated in the background) fade back into view (`transition: opacity 0.5s ease`).

---

## Continuous Improvement & Future Roadmap

### Technical Debt & Optimization

1. **Indicator Invalidation:** Currently, when an adjustment is applied, the downstream trigger simply deletes and rebuilds *all* indicators for that symbol. **Improvement:** Optimize the `technical_indicators` table by applying the same SQL division math to the indicator columns (e.g., `sma_20 = sma_20 / ratio`) instead of doing a full Pandas recalculation, saving significant CPU time.
2. **Vendor Pre-Adjusted Data:** `yfinance` offers `auto_adjust=True`. **Improvement:** Transition to fully relying on vendor-adjusted data, eliminating the need for manual SQL updates, though this requires re-downloading the entire history on every split.

### UI/UX Roadmap

1. **Action Annotations:** Add vertical dashed lines on the chart (`#chartView`) at the exact `action_date` with a small 'S' (Split) or 'D' (Dividend) icon at the bottom axis, so users understand why the price history looks different from raw exchange data.
