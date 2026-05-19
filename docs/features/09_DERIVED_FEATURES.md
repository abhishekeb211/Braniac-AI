# Feature 09: Derived Features & Pre-Calculator (Deep Specification)

Status: reference
Owner: platform engineering
Audience: engineering and product stakeholders
Last reviewed: 2026-05-19
Document class: reference


## Overview

The Derived Features Engine transforms raw technical indicator values into **higher-level analytical features** that capture market state, regime, and relative positioning. These derived features serve as inputs to ML models, setup evaluators, and signal scoring. Features include distance-from-moving-averages, EMA spreads, RSI zones, Bollinger squeeze detection, volume expansion states, and ADX trend strength classification.

---

## Architecture & Data Flow

```mermaid
graph LR
    IND[(technical_indicators)] --> PRE[Feature Pre-Calculator]
    PRE --> DERIVED[Derived Feature Columns]
    DERIVED --> DB[(technical_indicators - extended)]
    DERIVED --> ML[ML Model Features]
    DERIVED --> SETUP[Setup Evaluator]
    DERIVED --> SIGNAL[Signal Score Engine]
```

---

## Detailed Configuration Specifications

### Feature Discretization Rules

| Derived Feature | Categorical Logic |
|---|---|
| `rsi_zone` | `oversold` (<30), `overbought` (>70), `neutral` (30-70) |
| `adx_trend_strength` | `no_trend` (<20), `weak` (20-25), `strong` (25-50), `very_strong` (>50) |
| `bollinger_squeeze`| `True` if `bandwidth < 20-day minimum bandwidth * 1.1` |
| `volume_expansion` | `True` if `volume > 1.5 * vol_sma_20` |
| `trend_alignment` | `bullish` if `ema_5 > sma_20 > sma_50 > sma_200` |

---

## Code-Level Implementation Details

### Source File: `market_ai/features/feature_precalculator.py`

This module is designed to execute as a vectorizer applied across the entire dataframe at once.

```python
import pandas as pd
import numpy as np

def precalculate_derived_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Applies vector math to generate ML-ready derived features.
    """
    # 1. Distances (Normalized percentage distance from key levels)
    # Epsilon (1e-8) prevents division by zero
    df['dist_sma_20'] = (df['close'] - df['sma_20']) / (df['sma_20'] + 1e-8) * 100
    df['dist_sma_50'] = (df['close'] - df['sma_50']) / (df['sma_50'] + 1e-8) * 100
    df['dist_sma_200'] = (df['close'] - df['sma_200']) / (df['sma_200'] + 1e-8) * 100
    
    # 2. Spreads (Cross-indicator relationships)
    df['ema_5_20_spread'] = (df['ema_5'] - df['sma_20']) / (df['sma_20'] + 1e-8) * 100
    
    # 3. Categorical Regimes (Using numpy select for speed)
    conditions_rsi = [df['rsi_14'] < 30, df['rsi_14'] > 70]
    choices_rsi = ['oversold', 'overbought']
    df['rsi_zone'] = np.select(conditions_rsi, choices_rsi, default='neutral')
    
    conditions_adx = [
        df['adx'] < 20, 
        (df['adx'] >= 20) & (df['adx'] < 25),
        (df['adx'] >= 25) & (df['adx'] < 50)
    ]
    choices_adx = ['no_trend', 'weak', 'strong']
    df['adx_trend_strength'] = np.select(conditions_adx, choices_adx, default='very_strong')
    
    # 4. State Detection
    df['volume_expansion'] = df['volume'] > (1.5 * df['volume'].rolling(20).mean())
    
    return df
```

---

## API & Data Contracts

### Request: `GET /api/v1/features/derived/US_EQ_AAPL`

**Response Payload (JSON):**
```json
{
  "symbol": "US_EQ_AAPL",
  "timestamp": "2026-05-12T16:00:00Z",
  "derived_features": {
    "dist_sma_20": 2.45,
    "dist_sma_200": 15.2,
    "ema_5_20_spread": 1.1,
    "rsi_zone": "neutral",
    "adx_trend_strength": "strong",
    "volume_expansion": true,
    "trend_alignment": "bullish"
  }
}
```

---

## UI / UX Design Specifications

### Dashboard Setup Cards (`#dashboardView`)

Derived features summarize complex technicals into human-readable pills/badges that are displayed on trade Setup Cards.

### Design Tokens

| Token | Hex / Value | Badge Style |
|---|---|---|
| `--badge-bullish` | `rgba(16, 185, 129, 0.2)` | Green pill with green text |
| `--badge-bearish` | `rgba(239, 68, 68, 0.2)` | Red pill with red text |
| `--badge-neutral` | `rgba(148, 163, 184, 0.2)` | Slate pill with slate text |

### User Interaction Flow
1. **Setup Card Rendering:** When a setup is shown (e.g., Bullish Engulfing), a row of tags appears below the title.
2. **Tag Injection:** The UI reads the derived features JSON and applies tags:
   - `<span class="badge badge-bullish">Trend: Strong</span>` (From `adx_trend_strength`)
   - `<span class="badge badge-neutral">RSI: Neutral</span>` (From `rsi_zone`)
   - `<span class="badge badge-bullish">Vol Breakout</span>` (From `volume_expansion`)
3. **Hover Context:** Hovering over a badge provides the exact math: "RSI is 62.4 (Neutral zone is 30-70)".

---

## Continuous Improvement & Future Roadmap

### Technical Debt & Optimization

1. **Categorical Encoding for ML:** ML models (like LightGBM) can handle categoricals natively, but neural networks (like the CNN-BiLSTM) require one-hot or embedding encoding. **Improvement:** Add an automatic `get_nn_tensor()` method that converts `rsi_zone='oversold'` into a one-hot vector `[1, 0, 0]` before passing data to PyTorch.
2. **Dynamic Thresholds:** Hardcoding RSI 30/70 is suboptimal for strong trends where RSI 40 is the real support. **Improvement:** Implement dynamically shifting bands (e.g., RSI standard deviation bands) to define 'oversold' relative to the current 100-day regime.

### UI/UX Roadmap

1. **Feature Importance Heatmap:** Add an overlay on the ML view showing which of these derived features currently hold the highest SHAP value weight in the active model's decision-making process.
