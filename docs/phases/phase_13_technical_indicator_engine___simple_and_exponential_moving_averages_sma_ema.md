# Phase 13: Technical Indicator Engine - Simple and Exponential Moving Averages (SMA/EMA)

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 13** of the StockAI Platform.

### Core Goals
- Implement: Calculate standard moving average indicators over adjustable historical windows.
- Satisfy the following specific requirements:
- Program SMA models for standard intervals (10, 20, 50, 200).
- Program EMA models for standard intervals (5, 10, 20, 50, 200).
- Flag indicators as unavailable if historical price history is shorter than the calculation window.

---

## 2. Planning & Architecture
This component is organized as part of **Stage 3: Corporate Actions, Price Adjustments, and Ingestion**.

### Data Flow Diagram
```text
Source Trigger ──> [Function Processing] ──> [Quality Gates / Validation Check] ──> Database Write (hypertables)
                                            ├──> Security Audit Trail Logged
                                            └──> Prometheus Operational Metrics Scraped
```

---

## 3. Function & Database Specifications

For each core software component implemented in this phase, the following logical signatures and schema maps are defined:

### Function 1: `compute_moving_averages(prices: pd.Series, period: int, exponential: bool = False) -> pd.Series`
- **Parameters**: prices: pd.Series of closing prices; period: lookback window length; exponential: toggle for EMA computation.
- **Return Type**: pd.Series - Calculated moving average output values.
- **Purpose & Logic**: Calculates moving average trendlines over historical closing price series.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_13.py](file:///d:/Stock%20Market/tests/unit/test_phase_13.py)
  - Assert the following conditions:
  - Verify calculations using a mock series containing constant values and check that averages compute correctly.
- Test lookback boundaries: confirm NaN values are returned for indices within the initial window period.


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
`{"level": "INFO", "msg": "Moving averages computed for symbol RELIANCE. period: 200. Status: SUCCESS"}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "WARN", "msg": "Insufficient history for symbol MATIC. Row count: 45. Period 200 SMA skipped."}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: `ZeroDivisionError` or calculations failing due to missing values.
- **Impact**: Operational exception or system failures.
- **Resolution**: Clean inputs by dropping null rows or applying forward-fill methods before passing price series to calculation wrappers.


