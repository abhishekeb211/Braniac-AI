# Phase 29: Risk-Reward Calculation & Capital Sizing Engine

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 29** of the StockAI Platform.

### Core Goals
- Implement: Determine risk parameters and compute appropriate position sizing for validated setups.
- Satisfy the following specific requirements:
- Calculate precise risk per unit, reward per unit, and risk-reward ratio.
- Implement position sizing generator limiting risk to 1-2% of simulated account equity.
- Apply liquidity filters to ignore illiquid assets.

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

### Function 1: `calculate_position_size(account_equity: float, entry: float, stop_loss: float, risk_pct: float = 0.01) -> dict`
- **Parameters**: account_equity: capital size; entry/stop_loss: prices; risk_pct: max account risk percent (0.01 = 1%).
- **Return Type**: dict - Position size details containing target shares and total capital risk.
- **Purpose & Logic**: Calculates safe position sizing based on risk parameters.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_29.py](file:///d:/Stock%20Market/tests/unit/test_phase_28_29.py)
  - Assert the following conditions:
  - Verify that calculated shares are capped at maximum risk limits (e.g., 1% of a $100,000 portfolio).
- Confirm liquidity checks successfully block setups if target shares exceed 1% of daily volume.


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
`{"level": "INFO", "msg": "Sizing complete. Capital: 100000. Shares to buy: 142. Risk exposure: 1.0%"}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "ERROR", "msg": "Sizing skipped. Stop loss is too close to entry price (Zero Division Risk)."}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: Sizing engine suggests excessively large positions for tight stop losses.
- **Impact**: Operational exception or system failures.
- **Resolution**: Enforce absolute maximum capital limits (e.g., maximum 15% of total portfolio value per single setup).


