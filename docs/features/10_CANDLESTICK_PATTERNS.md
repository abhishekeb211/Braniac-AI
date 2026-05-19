# Feature 10: Candlestick Pattern Engine (Deep Specification)

Status: reference
Owner: platform engineering
Audience: engineering and product stakeholders
Last reviewed: 2026-05-19
Document class: reference


## Overview

The Candlestick Pattern Engine detects **single-candle**, **two-candle**, and **three-candle** Japanese candlestick patterns on OHLCV data. Each detection includes prior trend context, support/resistance context, volume confirmation, momentum confirmation, a confidence score, and confirmation status. Candlestick patterns alone are **never treated as trades** — they serve as one component of the composite signal system.

---

## Architecture & Data Flow

```mermaid
graph TD
    OHLCV[(ohlcv_bars)] --> SINGLE[Single Candle Detector]
    OHLCV --> MULTI[Multi-Candle Detector]
    SINGLE --> VALIDATE{Trend + Volume + Momentum Check}
    MULTI --> VALIDATE
    VALIDATE --> DB[(pattern_events)]
    DB --> CHART[Chart Markers]
    DB --> SETUP[Setup Evaluator]
```

---

## Detailed Configuration Specifications

### Strict Geometry Rules

Candlestick shapes are defined by exact mathematical ratios to prevent false positives.

| Pattern | Rule Logic |
|---|---|
| **Doji** | `Body_Size <= 0.05 * Total_Range` (Open and Close are nearly identical) |
| **Hammer** | `Lower_Wick >= 2 * Body_Size` AND `Upper_Wick <= 0.1 * Total_Range` |
| **Bullish Engulfing**| `Body(0) > Body(-1)` AND `Close(0) > Open(-1)` AND `Open(0) < Close(-1)` |
| **Morning Star** | Day 1: Strong Bear. Day 2: Gap down, small body (Doji). Day 3: Strong Bull, closing above Day 1 midpoint. |

### Confidence Scoring Weights

Confidence (0.0 to 1.0) is a sum of boolean validations:
- **Base Geometry Perfect:** +0.50
- **Prior Trend Alignment:** +0.20 (e.g., Hammer occurs after 3 down days)
- **Volume Expansion:** +0.15 (e.g., Engulfing bar has > average volume)
- **At Support/Resistance:** +0.15

---

## Code-Level Implementation Details

### Source File: `market_ai/features/candlestick_multi_detectors.py`

```python
import pandas as pd
from typing import List, Dict

def detect_engulfing(df: pd.DataFrame) -> List[Dict]:
    """
    Detects Bullish and Bearish Engulfing patterns over the last 2 candles.
    """
    if len(df) < 5:
        return []

    events = []
    # Use loc to get exactly the last two rows safely
    c0 = df.iloc[-1] # Current candle
    c1 = df.iloc[-2] # Previous candle
    
    # Calculate body sizes and directions
    c0_body = abs(c0['close'] - c0['open'])
    c1_body = abs(c1['close'] - c1['open'])
    
    is_c0_bull = c0['close'] > c0['open']
    is_c1_bear = c1['close'] < c1['open']
    
    is_c0_bear = c0['close'] < c0['open']
    is_c1_bull = c1['close'] > c1['open']

    # Bullish Engulfing Logic
    if is_c1_bear and is_c0_bull and c0['close'] > c1['open'] and c0['open'] < c1['close']:
        # Trend check (must be in a downtrend)
        trend = "downtrend" if c0['close'] < df.iloc[-5]['sma_20'] else "sideways"
        vol_conf = c0['volume'] > c1['volume']
        
        confidence = 0.5 + (0.2 if trend == "downtrend" else 0) + (0.15 if vol_conf else 0)
        
        events.append({
            "pattern_name": "Bullish Engulfing",
            "direction": "bullish",
            "candle_count": 2,
            "confidence": min(confidence, 1.0),
            "volume_confirmed": vol_conf,
            "prior_trend": trend
        })

    return events
```

---

## API & Data Contracts

### Request: `GET /api/v1/patterns/US_EQ_AAPL`

**Response Payload (JSON):**
```json
{
  "symbol": "US_EQ_AAPL",
  "timestamp": "2026-05-12T16:00:00Z",
  "active_patterns": [
    {
      "pattern_name": "Hammer",
      "pattern_type": "candlestick",
      "direction": "bullish",
      "confidence": 0.85,
      "prior_trend": "downtrend",
      "volume_confirmed": true,
      "status": "confirmed"
    }
  ]
}
```

---

## UI / UX Design Specifications

### Chart Annotations (`#dashboardView`)

Candlestick patterns are discrete point-in-time events and are rendered directly on the chart axes.

### Design Tokens

| Element | Style |
|---|---|
| **Bullish Icon** | Arrow Up (`▲`), Color: `--bullish-green` |
| **Bearish Icon** | Arrow Down (`▼`), Color: `--bearish-red` |
| **Placement** | 10px below Low (Bullish) or 10px above High (Bearish) |

### User Interaction Flow
1. **Rendering:** The charting library parses the `active_patterns` array and draws the `▲` icon exactly under the candle timestamp.
2. **Hover State:** Mouse over the icon changes the cursor to `help`. A custom tooltip pops up:
   * **Title:** Hammer (Bullish)
   * **Confidence:** 85% 
   * **Context:** Volume Confirmed, Downtrend.
3. **Toggle:** A toggle switch in the control bar allows hiding "Low Confidence (<70%)" patterns to declutter the screen.

---

## Continuous Improvement & Future Roadmap

### Technical Debt & Optimization

1. **TA-Lib Integration:** Writing native python for 24 candlestick patterns is prone to edge-case bugs. **Improvement:** Wrap the C-based `TA-Lib` library (e.g., `talib.CDLENGULFING`) for the core geometry detection, while keeping the custom Python logic purely for the context scoring (trend/volume validation).
2. **Lookahead Bias Protection:** Ensure the engine strictly only evaluates `df.iloc[:-1]` if the current daily bar has not yet closed, to prevent "forming" patterns from flickering.

### UI/UX Roadmap

1. **Pattern Replay Mode:** Add a button that automatically scrolls the chart back in time to highlight historically successful vs. failed instances of a specific pattern (e.g., "Show me the last 5 Bullish Engulfings on this chart").
