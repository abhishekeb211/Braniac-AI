# Feature 11: Chart Pattern Recognition Engine (Deep Specification)

Status: reference
Owner: platform engineering
Audience: engineering and product stakeholders
Last reviewed: 2026-05-19
Document class: reference


## Overview

The Chart Pattern Recognition Engine detects **geometric structural patterns** in price data using swing point analysis, trendline regression, and volume confirmation. It covers 12 MVP patterns and 12 advanced patterns, tracking each through a full lifecycle from `detected` → `forming` → `confirmed` → `invalidated` / `expired`. The engine uses ATR-adjusted tolerances, neckline detection, and breakout/breakdown confirmation with minimum volume thresholds.

---

## Architecture & Data Flow

```mermaid
graph TD
    OHLCV[(ohlcv_bars)] --> SWING[Swing Pivot Detector]
    SWING --> DOUBLE[Double Reversal Detector]
    SWING --> CONT[Continuation Pattern Detector]
    SWING --> ADV[Advanced Pattern Detector]

    DOUBLE --> |Double Top/Bottom| PE[(pattern_events)]
    CONT --> |Flags, Triangles| PE
    ADV --> |H&S, Wedges, Pennants| PE

    PE --> CHART[Chart Pattern Overlays]
    PE --> SETUP[Setup Generator]
    PE --> ALERT[Pattern Alert Dispatcher]
```

---

## Detailed Configuration Specifications

### Triangle Slope Classification Logic

| Pattern | Upper Boundary Slope ($m_{high}$) | Lower Boundary Slope ($m_{low}$) |
|---|---|---|
| Symmetrical Triangle | $< -0.05$ (Falling) | $> +0.05$ (Rising) |
| Ascending Triangle | $\approx 0$ ($\|m_{high}\| \le 0.02$, Flat) | $> +0.05$ (Rising) |
| Descending Triangle| $< -0.05$ (Falling) | $\approx 0$ ($\|m_{low}\| \le 0.02$, Flat) |

### Volume Breakout Gate

A pattern transitioning from `forming` to `confirmed` requires price to cross the boundary *and* volume to expand.
- **Rule:** `Breakout_Volume >= 1.5 * SMA(Volume, 14)`

---

## Code-Level Implementation Details

### Source File: `market_ai/features/advanced_patterns.py`

```python
import pandas as pd
import numpy as np
from typing import List, Dict

def detect_head_and_shoulders(df: pd.DataFrame, swings: pd.DataFrame) -> List[Dict]:
    """
    Detects Head and Shoulders using a 5-pivot sliding window.
    """
    events = []
    # Swings DataFrame contains ['index', 'type', 'price']
    highs = swings[swings['type'] == 'high'].reset_index(drop=True)
    lows = swings[swings['type'] == 'low'].reset_index(drop=True)
    
    if len(highs) < 3 or len(lows) < 2:
        return events
        
    for i in range(len(highs) - 2):
        s0, s2, s4 = highs.iloc[i], highs.iloc[i+1], highs.iloc[i+2]
        
        # Head must be highest
        if not (s2['price'] > s0['price'] and s2['price'] > s4['price']):
            continue
            
        # Shoulder symmetry (Max 3% difference)
        shoulder_diff = abs(s0['price'] - s4['price']) / max(s0['price'], s4['price'])
        if shoulder_diff > 0.03:
            continue
            
        # Find intermediate lows (Neckline)
        mask = (lows['index'] > s0['index']) & (lows['index'] < s4['index'])
        intermediate_lows = lows[mask]
        
        if len(intermediate_lows) >= 2:
            s1, s3 = intermediate_lows.iloc[0], intermediate_lows.iloc[1]
            neckline_price = (s1['price'] + s3['price']) / 2
            target_price = neckline_price - (s2['price'] - neckline_price)
            
            events.append({
                "pattern_name": "Head and Shoulders",
                "direction": "bearish",
                "confidence": 1.0 - (shoulder_diff / 0.03), # Score 0-1 based on symmetry
                "neckline_price": neckline_price,
                "target_price": target_price,
                "status": "forming"
            })
            
    return events
```

---

## API & Data Contracts

### Request: `GET /api/v1/patterns/US_EQ_AAPL`

**Response Payload (JSON):**
```json
{
  "active_patterns": [
    {
      "pattern_name": "Head and Shoulders",
      "pattern_type": "chart",
      "direction": "bearish",
      "status": "forming",
      "confidence": 0.92,
      "neckline_price": 165.50,
      "target_price": 150.00,
      "formation_progress": 85,
      "detected_at": "2026-05-10T16:00:00Z"
    }
  ]
}
```

---

## UI / UX Design Specifications

### Pattern Overlays (`#dashboardView`)

Chart patterns require drawing complex polygons and trendlines over the price chart.

### Design Tokens

| Element | Style |
|---|---|
| **Boundary Lines** | `stroke: rgba(255, 255, 255, 0.4); stroke-width: 1px; stroke-dasharray: 4 4` |
| **Neckline** | `stroke: #f59e0b; stroke-width: 2px` (Solid amber) |
| **Pattern Area** | `fill: rgba(59, 130, 246, 0.05)` (Faint blue shading inside the pattern) |
| **Target Line** | `stroke: #10b981; stroke-width: 1px; stroke-dasharray: 2 2` |

### User Interaction Flow
1. **Rendering:** When a Head & Shoulders is detected, the charting library draws a faint polygon connecting the 5 swing points (S0, S1, S2, S3, S4).
2. **Neckline Extrapolation:** The neckline is drawn starting from S1, passing through S3, and extending infinitely to the right.
3. **Formation Progress:** An alert badge on the sidebar indicates "H&S Forming (85%)".
4. **Confirmation:** If price closes below the extrapolated neckline with high volume, the pattern's status updates via WebSocket. The boundary lines turn solid, and the "Target Line" is drawn below.

---

## Continuous Improvement & Future Roadmap

### Technical Debt & Optimization

1. **Perceptually Important Points (PIP):** The current `detect_swing_points` uses a naive N-bar local maxima/minima window. **Improvement:** Implement the PIP algorithm or ZigZag with dynamic ATR thresholds to filter out market noise and identify structurally significant swings, improving pattern geometry scores.
2. **Dynamic Time Warping (DTW):** **Improvement:** Use DTW to compare the current price action against a library of 10,000 historically successful "perfect" Cup and Handle patterns, assigning a similarity score rather than relying purely on hardcoded rules.

### UI/UX Roadmap

1. **Pattern Screener:** Add a dedicated "Pattern Scanner" view (`#scannerView`) that displays a grid of mini-charts (sparklines) showing all assets currently in the `forming` (70-90% complete) state across the entire market, allowing users to hunt for impending breakouts.
