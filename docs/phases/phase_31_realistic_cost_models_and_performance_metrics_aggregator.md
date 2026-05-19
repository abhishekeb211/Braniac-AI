# Phase 31: Realistic Cost Models & Performance Metrics Aggregator

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 31** of the StockAI Platform.

### Core Goals
- Implement: Integrate transaction charges and compute strategy performance indices.
- Satisfy the following specific requirements:
- Integrate cost model containing commissions, taxes, and bid-ask slippage.
- Compute Win Rate, Profit Factor, Expectancy, and Max Drawdown metrics.
- Record performance details under `backtest_runs` and `backtest_trades` tables.

---

## 2. Planning & Architecture
This component is organized as part of **Stage 9: Realistic Cost Models, Performance Metrics & Walk-Forward Validation**.

### Data Flow Diagram
```text
Source Trigger ──> [Function Processing] ──> [Quality Gates / Validation Check] ──> Database Write (hypertables)
                                            ├──> Security Audit Trail Logged
                                            └──> Prometheus Operational Metrics Scraped
```

---

## 3. Function & Database Specifications

For each core software component implemented in this phase, the following logical signatures and schema maps are defined:

### Function 1: `calculate_trade_metrics(trades: List[BacktestTrade]) -> dict`
- **Parameters**: trades: List[BacktestTrade] - List of completed mock trade logs.
- **Return Type**: dict - Compiled metrics (Win Rate, Profit Factor, Expectancy, Max Drawdown).
- **Purpose & Logic**: Calculates aggregate performance metrics from completed backtest trade arrays.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_31.py](file:///d:/Stock%20Market/tests/unit/test_setup_backtester.py)
  - Assert the following conditions:
  - Assert that gross PnL matches net PnL plus computed costs and slippage.
- Verify drawdown calculations: confirm max drawdown aligns with peak-to-trough drops in simulated equity curves.


### Integration & System Validation Checks
- Run targeted integration test scopes:
  - CLI execution checks or API routing tests where applicable.
  - Assert clean status handling, database transactions integrity, and schema compliance.

---

## 5. Logging & Audit Requirements
Logging is centralized, structured in JSON format, and records the following default operational events:

### Success Execution Audit Logs
- Success log schema and matching metrics output format:
```json
`{"level": "INFO", "msg": "Trade metrics compiled. Expectancy: +1.25. Profit Factor: 1.84"}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "ERROR", "msg": "Metrics calculation skipped. No trades executed during simulation runs."}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: Win rates compute incorrectly if trades are closed on neutral/breakeven exits.
- **Impact**: Operational exception or system failures.
- **Resolution**: Ensure breakeven exits (PnL = 0) are excluded from win/loss ratio counts and verified separately.


