# Feature 12: Trading Setup Playbook Engine (Deep Specification)

Status: reference
Owner: platform engineering
Audience: engineering and product stakeholders
Last reviewed: 2026-05-19
Document class: reference


## Overview

The Trading Setup Playbook Engine evaluates pattern detections and indicator states against predefined **trading playbooks** to generate scored trade setups. It implements the **Anish Singh Thakur-style 8-point checklist** and **Power of Stocks-style setups**. Each setup receives a star rating (3-star, 5-star, or Super Setup) based on how many checklist criteria are satisfied. Setups that fail minimum criteria are automatically rejected.

---

## Architecture & Data Flow

```mermaid
graph TD
    PATTERNS[(pattern_events)] --> ENGINE[Setup Engine]
    INDICATORS[(technical_indicators)] --> ENGINE
    SR[Support/Resistance Levels] --> ENGINE
    ENGINE --> CHECKLIST[8-Point Checklist Evaluator]
    CHECKLIST --> SCORE{Star Rating}
    SCORE -->|0-2 points| REJECT[❌ Rejected]
    SCORE -->|3-4 points| WATCH[⭐⭐⭐ Watchlist Only]
    SCORE -->|5-7 points| VALID[⭐⭐⭐⭐⭐ Valid Candidate]
    SCORE -->|8 points| SUPER[🌟 Super Setup]
    VALID --> DB[(trading_setups)]
    SUPER --> DB
    WATCH --> DB
```

---

## Detailed Configuration Specifications

### The 8-Point Checklist Evaluator

| # | Checklist Item | Evaluation Logic | Score |
|---|---|---|---|
| 1 | **Trend Alignment** | Is setup direction == higher timeframe `adx_trend_direction`? | +1 |
| 2 | **Market Structure** | Is `close` above most recent Swing High (Bullish) or below Swing Low (Bearish)? | +1 |
| 3 | **200 EMA Check** | Is `close > ema_200` (Long) or `close < ema_200` (Short)? | +1 |
| 4 | **S/R Proximity** | Is `abs(close - nearest_support)` < 1%? | +1 |
| 5 | **Momentum Conf.** | Long: `rsi_14 > 50` AND `macd_hist > 0`. Short: `rsi_14 < 50` AND `macd_hist < 0`. | +1 |
| 6 | **Entry Candle** | Is the trigger candle a confirmed reversal pattern (e.g., Hammer/Engulfing)? | +1 |
| 7 | **Risk-Reward** | Is calculated `RRR >= 1.5`? | +1 |
| 8 | **Volume Expansion** | Is `volume > 1.5 * vol_sma_20` on the trigger candle? | +1 |

---

## Code-Level Implementation Details

### Source File: `market_ai/strategies/setup_engine.py`

```python
from typing import Dict, Any

class SetupEvaluator:
    def __init__(self, db_session):
        self.db = db_session

    def evaluate_checklist(self, symbol: str, direction: str, current_features: Dict[str, Any]) -> Dict[str, Any]:
        """Runs the 8-point checklist and assigns a star rating."""
        scores = {
            "trend": 1 if current_features.get('htf_trend') == direction else 0,
            "ema_200": 1 if (direction == 'long' and current_features['close'] > current_features['ema_200']) or \
                            (direction == 'short' and current_features['close'] < current_features['ema_200']) else 0,
            "momentum": 1 if (direction == 'long' and current_features['rsi_14'] > 50) or \
                             (direction == 'short' and current_features['rsi_14'] < 50) else 0,
            "volume": 1 if current_features['volume_expansion'] else 0,
            # ... other 4 checks
        }
        
        # Hardcoded for example, typically these are calculated
        scores['structure'] = 1
        scores['sr_proximity'] = 1
        scores['candle'] = 1
        scores['rrr'] = 1
        
        total_score = sum(scores.values())
        
        rating = "Rejected"
        if total_score >= 8: rating = "Super Setup"
        elif total_score >= 5: rating = "5-Star"
        elif total_score >= 3: rating = "3-Star"
        
        return {
            "total_score": total_score,
            "star_rating": rating,
            "breakdown": scores,
            "is_valid": total_score >= 5 # Only 5-star and above are valid candidates
        }
```

---

## API & Data Contracts

### Request: `GET /api/v1/setups/active`

**Response Payload (JSON):**
```json
{
  "symbol": "IN_EQ_TCS",
  "setup_name": "Bullish Engulfing at Support",
  "direction": "long",
  "star_rating": "5-Star",
  "checklist_score": 6,
  "checklist_breakdown": {
    "trend": 1, "structure": 1, "ema_200": 0, "sr_proximity": 1,
    "momentum": 1, "candle": 1, "rrr": 1, "volume": 0
  },
  "entry_price": 3850.00,
  "stop_loss": 3790.00,
  "target": 3980.00,
  "risk_reward_ratio": 2.16
}
```

---

## UI / UX Design Specifications

### Setup Card Component (`#alertsView`)

The Setup Card is the primary interface for the user to review and approve trades.

### Design Tokens

| Star Rating | Primary Color | Background Gradient |
|---|---|---|
| **Super Setup** | `#8b5cf6` (Purple) | `linear-gradient(135deg, rgba(139, 92, 246, 0.2), rgba(0,0,0,0))` |
| **5-Star** | `#f59e0b` (Amber) | `linear-gradient(135deg, rgba(245, 158, 11, 0.2), rgba(0,0,0,0))` |
| **3-Star** | `#64748b` (Slate) | `linear-gradient(135deg, rgba(100, 116, 139, 0.2), rgba(0,0,0,0))` |

### User Interaction Flow
1. **Card Layout:** Header contains Symbol and Setup Name. A prominent badge shows `★★★★★ (6/8)`.
2. **Checklist Expansion:** Clicking the badge expands an accordion detailing exactly which of the 8 checks passed (green checkmark `✓`) and failed (gray cross `✗`).
3. **Action Buttons:** At the bottom, two buttons: `[ Reject ]` (ghost button) and `[ Execute Paper Trade ]` (solid accent button).
4. **Post-Action:** Clicking Execute fires the API, displays a success toast, and fades the card out of the "Active Setups" view into the "Paper Trades" view.

---

## Continuous Improvement & Future Roadmap

### Technical Debt & Optimization

1. **Hardcoded Playbooks:** Currently, setups are hardcoded Python classes. **Improvement:** Implement a DSL (Domain Specific Language) or a visual Node-editor in the UI to allow users to create custom playbooks (e.g., "If RSI < 30 AND Close > SMA200 -> Create Setup") and save them to the database without deploying new code.

### UI/UX Roadmap

1. **Checklist Override:** Sometimes a 4/8 setup is visually perfect to a human. **Improvement:** Add a "Force Promote" button allowing admins to manually override a rejected setup, logging the manual override in the audit trail.
