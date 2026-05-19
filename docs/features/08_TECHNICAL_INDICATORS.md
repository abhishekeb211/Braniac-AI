# Feature 08: Technical Indicator Engine (Deep Specification)

Status: reference
Owner: platform engineering
Audience: engineering and product stakeholders
Last reviewed: 2026-05-19
Document class: reference


## Overview

The Technical Indicator Engine computes a comprehensive suite of technical indicators on OHLCV data and stores results in TimescaleDB hypertables. The engine covers **moving averages** (SMA, EMA), **volatility** (Bollinger Bands), **momentum oscillators** (RSI, MACD, Stochastic, CCI), **trend indicators** (Aroon, ADX/DMI), **volume indicators** (OBV, Chaikin A/D), and **swing markers** (ZigZag). All computations are strictly validated against golden reference datasets to prevent math errors.

---

## Architecture & Data Flow

```mermaid
graph TD
    OHLCV[(ohlcv_bars)] --> MA[Moving Averages Module]
    OHLCV --> VO[Volatility & Oscillators Module]
    OHLCV --> TV[Trend & Volume Module]
    OHLCV --> SW[Swing Detector]

    MA --> DB[(technical_indicators)]
    VO --> DB
    TV --> DB
    SW --> DB

    DB --> API["/features/{symbol}"]
    DB --> CHART[Dashboard Overlays]
    DB --> SIGNAL[Signal Score Engine]
```

---

## Detailed Configuration Specifications

### Indicator Mathematical Definitions

| Indicator | Core Formula / Logic |
|---|---|
| `SMA` | `Sum(Close, N) / N` |
| `EMA` | `Close * (2 / (N + 1)) + Previous EMA * (1 - (2 / (N + 1)))` |
| `Bollinger Bands`| `Mid = SMA(20)`, `Upper = Mid + (2 * StdDev(20))`, `Lower = Mid - (2 * StdDev(20))` |
| `RSI` | `100 - (100 / (1 + (AvgGain(14) / AvgLoss(14))))` |
| `MACD` | `Line = EMA(12) - EMA(26)`, `Signal = EMA(Line, 9)`, `Hist = Line - Signal` |
| `Aroon` | `Up = ((25 - Days_Since_25_High) / 25) * 100` |
| `ADX` | `Smoothed DX over 14 periods` |
| `OBV` | `If Close > Prev: +Vol. If Close < Prev: -Vol. Cumulative sum.` |

---

## Code-Level Implementation Details

### Source File: `market_ai/features/volatility_oscillators.py`

The implementation strictly uses `pandas` vectorized operations for performance. Loops are forbidden.

```python
import pandas as pd
import numpy as np

def compute_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """
    Computes Relative Strength Index using Wilder's Smoothing (not standard EMA).
    """
    delta = close.diff()
    
    # Separate gains and losses
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    
    # Wilder's smoothing requires a specific rolling logic
    # Initial averages
    avg_gain = gain.rolling(window=period, min_periods=period).mean()
    avg_loss = loss.rolling(window=period, min_periods=period).mean()
    
    # EWM for subsequent values (alpha = 1/period)
    avg_gain = gain.ewm(alpha=1/period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/period, adjust=False).mean()
    
    rs = avg_gain / avg_loss
    rsi = 100 - (100 / (1 + rs))
    
    # Handle division by zero (loss=0)
    rsi = rsi.fillna(100).replace([np.inf, -np.inf], 100)
    
    return rsi

def compute_bollinger_bands(close: pd.Series, period: int = 20, std_dev: float = 2.0):
    """Computes BB, returning Upper, Mid, Lower, Bandwidth, and %B."""
    mid = close.rolling(window=period, min_periods=period).mean()
    std = close.rolling(window=period, min_periods=period).std()
    
    upper = mid + (std_dev * std)
    lower = mid - (std_dev * std)
    
    # Derived metrics for ML
    bandwidth = (upper - lower) / mid
    percent_b = (close - lower) / (upper - lower)
    
    return upper, mid, lower, bandwidth, percent_b
```

---

## API & Data Contracts

### Request: `GET /api/v1/features/US_EQ_AAPL`

**Response Payload (JSON):**
```json
{
  "symbol": "US_EQ_AAPL",
  "timestamp": "2026-05-12T16:00:00Z",
  "indicators": {
    "sma_20": 172.45,
    "sma_50": 168.20,
    "sma_200": 155.80,
    "rsi_14": 62.4,
    "macd": {
      "line": 2.45,
      "signal": 1.90,
      "histogram": 0.55
    },
    "bollinger": {
      "upper": 178.50,
      "lower": 166.40,
      "percent_b": 0.85
    }
  }
}
```

---

## UI / UX Design Specifications

### Chart Overlays & Colors

The dashboard uses a unified color language for technical indicators to reduce cognitive load.

### Design Tokens

| Indicator | Style |
|---|---|
| `SMA 20` | `stroke: #3b82f6` (Blue), `stroke-width: 2px` |
| `SMA 50` | `stroke: #f59e0b` (Amber), `stroke-width: 2px` |
| `SMA 200`| `stroke: #ef4444` (Red), `stroke-width: 3px` |
| `Bollinger`| `fill: rgba(59, 130, 246, 0.1)`, `stroke: rgba(59, 130, 246, 0.5) dashed` |
| `MACD Hist`| `fill: #10b981` (Positive), `fill: #ef4444` (Negative) |

### User Interaction Flow
1. **Indicator Toggle:** A side panel on the chart allows toggling indicators via checkboxes.
2. **Sub-pane Rendering:** Oscillators (RSI, MACD, OBV) render in separate panes *below* the main price chart. The grid system dynamically adjusts heights (`grid-template-rows: 3fr 1fr 1fr`).
3. **Crosshair Sync:** Moving the mouse over the price chart draws a vertical crosshair that syncs across all sub-panes, displaying exact indicator values in a floating legend at the top-left of each pane.

---

## Continuous Improvement & Future Roadmap

### Technical Debt & Optimization

1. **Incremental Computation:** Currently, `compute_all_indicators()` re-runs over a 300-day dataframe every time a new daily bar arrives. **Improvement:** Implement stateful streaming computation. Store the exact state (e.g., EWM accumulators) in Redis, and compute *only* the single newest bar in O(1) time, drastically reducing CPU usage.
2. **GPU Acceleration:** `pandas` is CPU-bound. **Improvement:** If the asset universe expands to 5,000+ symbols, swap `pandas` for `cuDF` (RAPIDS) to run the rolling calculations on GPU.

### UI/UX Roadmap

1. **Custom Indicator Builder:** Allow users to write simple JavaScript or PineScript-like formulas in the UI to combine variables (e.g., `(RSI + MFI) / 2`) and plot them instantly.
