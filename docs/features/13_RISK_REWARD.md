# Feature 13: Risk-Reward Calculation Engine (Deep Specification)

Status: reference
Owner: platform engineering
Audience: engineering and product stakeholders
Last reviewed: 2026-05-19
Document class: reference


## Overview

The Risk-Reward Engine validates every trade setup by calculating entry, stop loss, targets, risk-reward ratio, and position sizing. It enforces minimum RRR thresholds per strategy family and provides capital sizing simulations. No setup can proceed to signal generation without passing risk-reward validation.

---

## Architecture & Data Flow

```mermaid
graph LR
    SETUP[(trading_setups)] --> RR[Risk-Reward Calculator]
    RR --> VALIDATE{RRR ≥ Threshold?}
    VALIDATE -->|Yes| PASS[Setup Validated]
    VALIDATE -->|No| REJECT[Setup Rejected]
    PASS --> SIZING[Position Sizing Simulator]
    SIZING --> COST[Virtual Cost Model]
    COST --> SIGNAL[Signal Engine]
```

---

## Detailed Configuration Specifications

### Risk Rules & Constraints

| Rule | Parameter | Purpose |
|---|---|---|
| `MAX_ACCOUNT_RISK_PCT` | `0.01` (1%) | Caps maximum theoretical loss per trade relative to total capital. |
| `MIN_RRR_DEFAULT` | `1.5` | Baseline RRR required for any checklist setup. |
| `MIN_RRR_EMA5` | `3.0` | 5 EMA strategy has a low win rate, so it requires high RRR to be profitable. |
| `ATR_SL_MULTIPLIER` | `1.2` | Stop losses are placed 1.2x ATR below support to prevent hunting. |

### Transaction Cost Model (India Equity Example)

| Fee Type | Rate | Description |
|---|---|---|
| Brokerage | ₹20 or 0.05% | Standard discount broker fee (whichever is lower). |
| STT | 0.1% | Securities Transaction Tax (Delivery). |
| Exchange TXN | 0.00345% | NSE transaction charge. |
| GST | 18% | On brokerage + exchange fees. |
| Slippage | 0.05% | Assumed execution variance against the quote. |

---

## Code-Level Implementation Details

### Source File: `market_ai/risk/risk_manager.py`

```python
import math
from typing import Dict

class RiskManager:
    def __init__(self, account_capital: float = 100000.0, risk_pct: float = 0.01):
        self.capital = account_capital
        self.risk_pct = risk_pct
        self.max_risk_amount = self.capital * self.risk_pct

    def calculate_position_size(self, entry: float, stop_loss: float) -> Dict[str, float]:
        """
        Calculates position size based on fixed fractional risk.
        """
        risk_per_share = abs(entry - stop_loss)
        if risk_per_share <= 0:
            raise ValueError("Stop loss cannot equal or exceed entry price in trade direction.")
            
        # Max shares we can buy without risking more than 1% of capital
        theoretical_shares = self.max_risk_amount / risk_per_share
        
        # Must be whole numbers for equities
        actual_shares = math.floor(theoretical_shares)
        
        # Re-calculate actual risk based on whole shares
        actual_risk = actual_shares * risk_per_share
        margin_required = actual_shares * entry
        
        if margin_required > self.capital:
            # Fallback: Can't afford the 1% risk position size, cap at max capital
            actual_shares = math.floor(self.capital / entry)
            actual_risk = actual_shares * risk_per_share
            margin_required = actual_shares * entry

        return {
            "quantity": actual_shares,
            "risk_amount": actual_risk,
            "margin_required": margin_required,
            "risk_per_share": risk_per_share
        }
```

---

## API & Data Contracts

### Request: `POST /api/v1/risk/simulate`

**Payload:**
```json
{
  "entry_price": 150.0,
  "stop_loss": 145.0,
  "target": 165.0,
  "capital": 50000.0
}
```

**Response (JSON):**
```json
{
  "risk_reward_ratio": 3.0,
  "position_size": 100,
  "max_loss": 500.0,
  "max_profit": 1500.0,
  "margin_required": 15000.0,
  "costs": {
    "brokerage": 20.0,
    "slippage_est": 7.5,
    "net_profit": 1472.5
  }
}
```

---

## UI / UX Design Specifications

### Risk Profile Simulator (`#alertsView` -> Setup Modal)

Before executing a trade, the user views a simulated risk profile.

### Design Tokens

| Element | Style |
|---|---|
| **Risk Amount Text** | `color: #ef4444; font-weight: 700; font-family: 'JetBrains Mono', monospace` |
| **Profit Amount Text**| `color: #10b981; font-weight: 700; font-family: 'JetBrains Mono', monospace` |
| **Progress Bar** | Split bar: Left side red (risk size), right side green (reward size). Flex-basis proportional to RRR. |

### User Interaction Flow
1. **Slider Input:** The modal includes a slider labeled "Risk Tolerance" (0.5% to 2.0%, default 1.0%).
2. **Real-time Recalculation:** As the user drags the slider, the `quantity`, `margin_required`, and `max_loss` numbers update instantaneously via a lightweight JS function (no API call needed).
3. **Constraint Warning:** If the slider pushes `margin_required` past available capital, the text turns orange and a tooltip appears: "Exceeds available buying power. Quantity capped."

---

## Continuous Improvement & Future Roadmap

### Technical Debt & Optimization

1. **Static Slippage:** Slippage is currently hardcoded at 0.05%. **Improvement:** Dynamically calculate slippage based on the asset's Average True Range (ATR) and recent order book liquidity (if tick data is available).
2. **Margin Isolation:** Currently assumes cash trading (1x leverage). **Improvement:** Add configurable margin multipliers per asset class (e.g., 5x for Intraday India Equities, 10x for Crypto Futures) to accurately simulate leveraged position sizing.

### UI/UX Roadmap

1. **Portfolio Heatmap:** Add a risk heatmap showing correlated exposure. E.g., if you have 5 open trades all risking 1% on Tech stocks, the heatmap warns that a sector-wide crash could result in a 5% portfolio drawdown.
