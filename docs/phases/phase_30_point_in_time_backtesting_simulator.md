# Phase 30: Point-in-Time Backtesting Simulator

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 30** of the StockAI Platform.

### Core Goals
- Implement: Create a backtest execution model designed to prevent forward-looking bias during historical simulations.
- Satisfy the following specific requirements:
- Index candle series using historical timelines to prevent look-ahead leaks.
- Match entries against the defined `signal_available_at` timestamp.
- Execute exit order logs if targets or stop levels are crossed.

---

## 2. Planning & Architecture
This component is organized as part of **Stage 8: Risk-Reward, Sizing & Point-in-Time Backtesting Engine**.

### Data Flow Diagram
```text
Source Trigger ──> [Function Processing] ──> [Quality Gates / Validation Check] ──> Database Write (hypertables)
                                            ├──> Security Audit Trail Logged
                                            └──> Prometheus Operational Metrics Scraped
```

---

## 3. Function & Database Specifications

For each core software component implemented in this phase, the following logical signatures and schema maps are defined:

### Function 1: `run_backtest(db: Session, setup_template: str, start: datetime, end: datetime) -> BacktestRun`
- **Parameters**: db session; setup_template name; start/end datetime boundaries.
- **Return Type**: BacktestRun - Run metadata and aggregated performance metrics.
- **Purpose & Logic**: Runs a historical walk-forward backtest simulation over target setup templates.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_30.py](file:///d:/Stock%20Market/tests/unit/test_setup_backtester.py)
  - Assert the following conditions:
  - Run backtest tests: verify that the simulation engine does not see future price data during runs.
- Confirm trades trigger entries and exits exactly on execution parameters boundaries.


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
`{"level": "INFO", "msg": "Backtest complete. Run ID: 124. Strategy: InsideBar. Total trades: 42"}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "CRITICAL", "msg": "Backtest aborted. Inconsistent price histories detected for target periods."}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: Backtest displays unrealistically high returns due to look-ahead bias.
- **Impact**: Operational exception or system failures.
- **Resolution**: Ensure entries are strictly executed on the next opening price *after* the signal availability timestamp.


