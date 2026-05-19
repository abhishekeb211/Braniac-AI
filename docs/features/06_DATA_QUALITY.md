# Feature 06: Data Quality Engine (Deep Specification)

Status: reference
Owner: platform engineering
Audience: engineering and product stakeholders
Last reviewed: 2026-05-19
Document class: reference


## Overview

The Data Quality Engine validates all ingested OHLCV data against a comprehensive set of rules and assigns quality status values that control downstream processing. When data quality fails, **indicators, patterns, setups, and signals are automatically blocked** — no manual intervention required. This prevents the platform from generating unreliable research signals based on corrupt or incomplete data.

---

## Architecture & Data Flow

```mermaid
graph TD
    INGEST[New OHLCV Data Ingested] --> QC{Data Quality Engine}
    QC -->|10 Validation Checks| STATUS["Quality Status Assigned"]
    STATUS -->|clean| IND[Indicator Engine]
    STATUS -->|warning| IND_WARN[Indicator Engine + Warning Badge]
    STATUS -->|failed| BLOCK_IND[❌ Block Indicators]
    STATUS -->|incomplete| BLOCK_PAT[❌ Block Patterns]
    STATUS -->|adjustment_pending| BLOCK_SETUP[❌ Block Setups]
    STATUS -->|stale| BLOCK_SIG[❌ Block Signals]
    BLOCK_IND --> DASH_WARN[Dashboard Warning]
    BLOCK_PAT --> DASH_WARN
    BLOCK_SETUP --> DASH_WARN
    BLOCK_SIG --> DASH_WARN
```

---

## Detailed Configuration Specifications

### Quality Status Enum

| Status | Meaning | Downstream Block Effect |
|---|---|---|
| `clean` | All validations passed | None |
| `warning` | Minor anomaly detected (e.g., volume spike) | None (Warning shown on UI) |
| `failed` | Critical validation failure (e.g., Close < Low) | **Blocks ALL downstream (Indicators, Patterns, Signals)** |
| `stale` | No fresh data received for > 2 trading days | **Blocks Signals** |
| `incomplete` | Session missing candles (intraday) | **Blocks Patterns** |
| `adjustment_pending` | Corporate action not applied | **Blocks Setups and Signals** |

---

## Code-Level Implementation Details

### Source File: `market_ai/data/validation.py`

```python
import pandas as pd
from typing import Dict, List, Any

class DataQualityEngine:
    def __init__(self, outlier_std_dev: float = 4.0):
        self.outlier_std_dev = outlier_std_dev

    def validate_ohlcv(self, df: pd.DataFrame, symbol: str) -> Dict[str, Any]:
        """Runs the 10 core checks and returns a composite status."""
        issues = []
        status = "clean"
        
        # Check 3: Invalid OHLC Relationships
        invalid_ohlc = df[
            (df['high'] < df['low']) | 
            (df['open'] > df['high']) | 
            (df['open'] < df['low']) | 
            (df['close'] > df['high']) | 
            (df['close'] < df['low'])
        ]
        if not invalid_ohlc.empty:
            issues.append({"check": "invalid_ohlc", "rows_affected": len(invalid_ohlc)})
            status = "failed" # Critical failure
            
        # Check 4: Zero Volume
        zero_vol = df[df['volume'] == 0]
        if not zero_vol.empty and "crypto" not in symbol:
            issues.append({"check": "zero_volume", "rows_affected": len(zero_vol)})
            if status != "failed": status = "warning"
            
        # Check 5: Outlier Detection (Z-Score on Returns)
        df['returns'] = df['close'].pct_change()
        mean = df['returns'].mean()
        std = df['returns'].std()
        outliers = df[abs(df['returns'] - mean) > (self.outlier_std_dev * std)]
        if not outliers.empty:
            issues.append({"check": "price_outlier", "rows_affected": len(outliers)})
            if status != "failed": status = "warning"

        return {
            "status": status,
            "issues": issues,
            "issues_count": len(issues)
        }
```

### Blocking Guard Example

```python
# market_ai/data/blocking_guard.py
def can_generate_signals(symbol: str, db: Session) -> bool:
    latest_quality = db.query(DataQuality).filter(DataQuality.symbol == symbol).order_by(desc('check_date')).first()
    if latest_quality.status in ("failed", "stale", "adjustment_pending"):
        return False
    return True
```

---

## API & Data Contracts

### Request: `GET /api/v1/audit/data-sources/{symbol}`

**Response Payload (JSON):**
```json
{
  "symbol": "IN_EQ_RELIANCE",
  "latest_status": "warning",
  "last_check_time": "2026-05-12T16:05:00Z",
  "history": [
    {
      "date": "2026-05-12",
      "status": "warning",
      "issues": [{"check": "price_outlier", "rows_affected": 1}]
    },
    {
      "date": "2026-05-11",
      "status": "clean",
      "issues": []
    }
  ]
}
```

---

## UI / UX Design Specifications

### Dashboard Warnings

Data quality is critical and must interrupt the user's workflow if failed.

### Design Tokens

| Token | Hex / Value | Purpose |
|---|---|---|
| `--badge-bg-warn` | `rgba(245, 158, 11, 0.2)` | Amber background for `warning` |
| `--badge-bg-fail` | `rgba(239, 68, 68, 0.2)` | Red background for `failed` |
| `--badge-bg-clean` | `rgba(16, 185, 129, 0.2)` | Green background for `clean` |

### User Interaction Flow
1. **Global Warning Banner:** If the active symbol has a `failed` or `adjustment_pending` status, a full-width banner appears at the top of `#dashboardView` (`position: sticky`).
    - *Text:* "⚠️ Data Quality Error: Signal generation suspended for this asset. [View Details]"
2. **Setup Cards Disabled:** On the AI Alerts ledger, any pre-existing setups for a newly failed asset are grayed out (`opacity: 0.5; filter: grayscale(100%)`) with a "Data Quality Suspended" overlay.
3. **Chart Overlay:** The chart background gets a subtle diagonal striped pattern (`repeating-linear-gradient`) to visually indicate the data cannot be trusted.

---

## Continuous Improvement & Future Roadmap

### Technical Debt & Optimization

1. **Auto-Healing Mechanisms:** Currently, a `failed` status requires a manual backfill via CLI to overwrite bad data. **Improvement:** Implement an auto-healing worker. If `failed` is detected due to a bad vendor chunk, the worker automatically deletes the chunk, rotates to the fallback vendor (e.g., AlphaVantage instead of Yahoo), and re-ingests.
2. **Volume Profiling:** Check 4 simply looks for 0 volume. **Improvement:** Implement dynamic volume thresholds based on the 30-day average, flagging days where volume is < 10% of the average as `incomplete`.

### UI/UX Roadmap

1. **Data Quality Explorer:** Add a dedicated modal where admins can view the exact raw rows that caused a failure (e.g., showing the exact timestamp where High < Low) to aid in vendor bug reporting.
