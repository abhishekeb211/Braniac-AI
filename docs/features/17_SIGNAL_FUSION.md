# Feature 17: Signal Score Fusion Engine (Deep Specification)

Status: reference
Owner: platform engineering
Audience: engineering and product stakeholders
Last reviewed: 2026-05-19
Document class: reference


## Overview

The Signal Score Fusion Engine combines **technical indicators**, **news sentiment**, and **backtest evidence** into a single composite score using a weighted average formula. The weights are: **Technical 70%**, **Sentiment 20%**, **Backtest 10%**. The engine also applies event-risk penalties and data-quality penalties to downgrade scores when conditions warrant caution.

---

## Architecture & Data Flow

```mermaid
graph LR
    TECH[Technical Score 0-1] -->|70%| FUSION[Fusion Engine]
    SENT[Sentiment Score 0-1] -->|20%| FUSION
    BT[Backtest Score 0-1] -->|10%| FUSION
    FUSION --> PENALTY{Penalty Checks}
    PENALTY -->|Event Risk| ADJ[Adjusted Score]
    PENALTY -->|Data Quality| ADJ
    ADJ --> COMPOSITE[Composite Signal Score]
```

---

## Detailed Configuration Specifications

### Fusion Weight Matrix

| Component | Default Weight | Range | Definition |
|---|---|---|---|
| Technical | `0.70` | 0.0 - 1.0 | Setup checklist score + pattern confidence + volume expansion |
| Sentiment | `0.20` | -1.0 - 1.0 | Alignment of recent news with the trade direction |
| Backtest | `0.10` | 0.0 - 1.0 | Historical win rate of the setup |

### Penalty Logic

Penalties are multiplicative, applied after the base fusion score is calculated.

| Penalty Type | Condition | Multiplier |
|---|---|---|
| `Data Warning` | Data Quality == `warning` | `* 0.90` (10% reduction) |
| `Event Risk` | High impact earnings/macro event < 48hrs | `* 0.75` (25% reduction) |
| `Low Liquidity` | Volume SMA20 < Strategy Minimum | `* 0.50` (50% reduction) |

---

## Code-Level Implementation Details

### Source File: `market_ai/signals/score_engine.py`

```python
import math

class SignalScoreEngine:
    def __init__(self):
        self.weights = {
            "technical": 0.70,
            "sentiment": 0.20,
            "backtest": 0.10
        }

    def compute_fusion_score(
        self, 
        tech_score: float, 
        sentiment_score: float, 
        backtest_score: float, 
        penalties: list[str]
    ) -> float:
        """
        Computes the weighted composite score and applies penalties.
        All input scores must be normalized between 0.0 and 1.0.
        """
        # Base Weighted Average
        base_score = (
            (tech_score * self.weights['technical']) +
            (sentiment_score * self.weights['sentiment']) +
            (backtest_score * self.weights['backtest'])
        )
        
        # Multiplicative Penalties
        multiplier = 1.0
        if "data_warning" in penalties:
            multiplier *= 0.90
        if "event_risk" in penalties:
            multiplier *= 0.75
        if "rumor_source" in penalties:
            multiplier *= 0.50 # Severe penalty for Tier 4 news

        final_score = base_score * multiplier
        
        # Clamp between 0.0 and 1.0 to prevent mathematical artifacts
        return max(0.0, min(1.0, final_score))
        
    def normalize_sentiment(self, direction: str, sentiment: str, conf: float) -> float:
        """
        Aligns sentiment with trade direction.
        If long and news is positive -> Score 1.0
        If long and news is negative -> Score 0.0
        """
        if sentiment == "neutral": return 0.5
        
        is_aligned = (direction == "long" and sentiment == "positive") or \
                     (direction == "short" and sentiment == "negative")
                     
        # If aligned, score goes 0.5 -> 1.0 based on confidence. If opposed, 0.5 -> 0.0
        if is_aligned:
            return 0.5 + (0.5 * conf)
        else:
            return 0.5 - (0.5 * conf)
```

---

## API & Data Contracts

### Request: `GET /api/v1/audit/signals/1234/fusion-details`

**Response Payload (JSON):**
```json
{
  "signal_id": 1234,
  "base_scores": {
    "technical": 0.85,
    "sentiment": 0.90,
    "backtest": 0.65
  },
  "weights": {"technical": 0.7, "sentiment": 0.2, "backtest": 0.1},
  "raw_composite": 0.84,
  "penalties_applied": ["data_warning"],
  "final_fusion_score": 0.756
}
```

---

## UI / UX Design Specifications

### Fusion Breakdown Radar Chart (`#alertsView` -> Signal Detail)

A visual representation of how the final score was derived helps users trust the system.

### Design Tokens

| Element | Style |
|---|---|
| **Radar Polygon** | `fill: rgba(59, 130, 246, 0.4); stroke: #3b82f6` |
| **Penalty Alert Text** | `color: #f59e0b; font-size: 0.85rem` |

### User Interaction Flow
1. **Visual Breakdown:** The UI renders a small 3-axis Radar Chart (Technical, Sentiment, Backtest).
2. **Polygon Shape:** A perfectly balanced, high-confidence signal draws a large triangle. If the signal is purely technical but news is bad, the shape skews heavily toward the Technical axis.
3. **Penalty Notification:** If `penalties_applied` is not empty, a yellow warning banner appears below the radar chart: `"Score reduced by 10% due to active Data Quality warning on this asset."`

---

## Continuous Improvement & Future Roadmap

### Technical Debt & Optimization

1. **Static Weights:** Currently, 70/20/10 weights are hardcoded. **Improvement:** Implement Dynamic Weighting using a meta-ML model. If the VIX (volatility index) spikes > 30, the system automatically increases the Technical weight to 90% and ignores Backtest weight, as historical backtests are less reliable during black swan crashes.

### UI/UX Roadmap

1. **Score Sensitivity Sliders:** Add an interactive "What-If" slider panel allowing the user to temporarily change the 70/20/10 weights in the UI to see how the signal score would change if they personally favored Fundamentals over Technicals.
