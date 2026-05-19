# Feature 14: Backtesting & Walk-Forward Engine (Deep Specification)

Status: reference
Owner: platform engineering
Audience: engineering and product stakeholders
Last reviewed: 2026-05-19
Document class: reference


## Overview

The Backtesting Engine validates trading setups against historical data using **walk-forward validation**, **realistic cost models**, and **comprehensive bias controls**. It prevents look-ahead bias, survivorship bias, and parameter overfitting. Only setups that pass backtesting with acceptable metrics can be promoted to active use through a **human review approval workflow**.

---

## Architecture & Data Flow

```mermaid
graph TD
    SETUP[(trading_setups)] --> BT[Backtest Engine]
    OHLCV[(ohlcv_bars - adjusted)] --> BT
    BT --> WF[Walk-Forward Splitter]
    WF --> SIM[Trade Simulator]
    SIM --> COST[Cost Model]
    COST --> METRICS[Performance Metrics]
    METRICS --> PROMO{Promotion Gate}
    PROMO -->|Passes + Human Approval| ACTIVE[Setup Promoted]
    PROMO -->|Fails| REJECT[Setup Rejected]
    METRICS --> DB[(backtest_runs / backtest_trades)]
```

---

## Detailed Configuration Specifications

### Walk-Forward Validation Setup

Walk-forward validation prevents curve-fitting by training on past data and testing on unseen future data, rolling forward over time.

| Parameter | Value | Description |
|---|---|---|
| `train_window` | 12 months | In-sample optimization period |
| `test_window` | 3 months | Out-of-sample validation period |
| `step_size` | 3 months | How far the window rolls forward |
| `total_folds` | 5+ | Number of out-of-sample segments |

### Strict Promotion Criteria

A setup automatically fails backtest validation if it misses any of these thresholds on the **Out-of-Sample (Test)** data:

1. `win_rate >= 0.45` (45%)
2. `profit_factor >= 1.5`
3. `max_drawdown <= 0.15` (15%)
4. `num_trades >= 30` (Statistical significance requirement)

---

## Code-Level Implementation Details

### Source File: `market_ai/backtesting/simulator.py`

The simulator relies on vectorized pandas logic where possible, falling back to numba-compiled loops for path-dependent logic (like trailing stops).

```python
import pandas as pd
import numpy as np

class TradeSimulator:
    def __init__(self, df: pd.DataFrame):
        # df must contain point-in-time features, entry_signals, and exit_signals
        self.df = df
        
    def simulate(self) -> pd.DataFrame:
        """Simulates trades and returns an equity curve."""
        # Shift signals by 1 to prevent lookahead bias (trade executes on NEXT open)
        self.df['execute_long'] = self.df['signal_long'].shift(1)
        self.df['execute_exit'] = self.df['signal_exit'].shift(1)
        
        in_position = False
        entry_price = 0.0
        equity = 100000.0
        equity_curve = []
        
        for index, row in self.df.iterrows():
            if not in_position and row['execute_long']:
                in_position = True
                entry_price = row['open'] # Execution at open
                
            elif in_position and row['execute_exit']:
                in_position = False
                exit_price = row['open']
                
                # Calculate return
                trade_return = (exit_price - entry_price) / entry_price
                equity = equity * (1 + trade_return)
                
            equity_curve.append(equity)
            
        self.df['equity'] = equity_curve
        return self.df
```

---

## API & Data Contracts

### Request: `POST /api/v1/backtest/run`

**Payload:**
```json
{
  "setup_id": "setup_bullish_engulfing",
  "symbol_universe": ["US_EQ_AAPL", "US_EQ_MSFT"],
  "start_date": "2020-01-01",
  "end_date": "2026-01-01",
  "initial_capital": 100000,
  "transaction_costs": {"brokerage": 0.0005, "slippage": 0.0005}
}
```

**Response (JSON):**
```json
{
  "run_id": 984,
  "status": "completed",
  "metrics": {
    "total_trades": 142,
    "win_rate": 0.52,
    "profit_factor": 1.84,
    "max_drawdown": 0.08,
    "sharpe_ratio": 1.2
  },
  "passed_promotion_gate": true
}
```

---

## UI / UX Design Specifications

### Backtest Lab Dashboard (`#backtestLabView`)

The Lab is a complex view for reviewing simulated equity curves.

### Design Tokens

| Element | Style |
|---|---|
| **Equity Curve Line** | `stroke: #3b82f6` (Blue), area below filled with `linear-gradient` |
| **Drawdown Underwater Chart** | `fill: rgba(239, 68, 68, 0.3)` (Red shading for drawdowns) |
| **Pass/Fail Badge** | Large, prominent stamp. Pass: Green outline. Fail: Red outline. |

### User Interaction Flow
1. **Execution:** User clicks "Run Backtest". A progress bar appears (backtests can take 10-30 seconds).
2. **Result Rendering:** The UI renders an interactive ApexChart or LightweightCharts instance showing the Equity Curve overlaid on the Benchmark (e.g., S&P 500 Buy & Hold in gray).
3. **Drawdown Analysis:** Below the main chart is an "Underwater Chart" that shows depth and duration of drawdowns.
4. **Governance Action:** If `passed_promotion_gate == true`, a button unlocks for Admins: `[ Promote Setup to Live ]`. Clicking it records the admin's ID and enables the setup for live Signal Generation.

---

## Continuous Improvement & Future Roadmap

### Technical Debt & Optimization

1. **Python Loop Performance:** Iterating through rows (`iterrows`) in `TradeSimulator` is extremely slow in Python. **Improvement:** Rewrite the core simulation loop in Cython, or use `numba.njit` to compile the loop to machine code, reducing simulation time from 15 seconds to 50 milliseconds.
2. **Intraday Memory Limits:** Backtesting 5-minute candles over 5 years across 35 assets requires ~10GB of RAM. **Improvement:** Implement chunked backtesting, calculating metrics on smaller time windows and aggregating the results, avoiding loading the entire dataset into memory at once.

### UI/UX Roadmap

1. **Trade Scatter Plot:** Add a scatter plot showing Trade Duration (X-axis) vs Profit/Loss (Y-axis). This visually reveals if winning trades take longer to play out than losing trades, highlighting optimal time-based exit strategies.
