# Phase 14: Technical Indicator Engine - Volatility and Oscillators (RSI, MACD, Bollinger Bands)

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 14** of the StockAI Platform.

### Core Goals
- Implement: Calculate standard momentum oscillators and price boundary indicators.
- Satisfy the following specific requirements:
- Program Relative Strength Index (RSI 14) calculations.
- Program Bollinger Bands (average line, upper envelope, lower envelope, bandwidth, percent-B).
- Program Moving Average Convergence Divergence (MACD line, signal line, histogram).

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

### Function 1: `compute_rsi(prices: pd.Series, period: int = 14) -> pd.Series`
- **Parameters**: prices: closing series; period: calculations timeframe.
- **Return Type**: pd.Series - RSI momentum indicators.
- **Purpose & Logic**: Calculates the standard Relative Strength Index to identify potential overbought or oversold zones.

### Function 2: `compute_bollinger_bands(prices: pd.Series, period: int = 20, std_dev: float = 2.0) -> pd.DataFrame`
- **Parameters**: prices series; period length; standard deviation multiplier.
- **Return Type**: pd.DataFrame - Bollinger Bands (upper, basis, lower lines).
- **Purpose & Logic**: Calculates Bollinger Bands volatility envelopes over closing price series.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_14.py](file:///d:/Stock%20Market/tests/unit/test_phase_14.py)
  - Assert the following conditions:
  - Test extreme price inputs: confirm RSI is bounded within a strict 0 to 100 range.
- Cross-check computed indicator outputs against reference TA-Lib indicator calculations.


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
`{"level": "INFO", "msg": "Bollinger Bands calculated successfully for asset NVDA. Volatility within normal range."}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "ERROR", "msg": "MACD calculation error. Calculation failed due to infinite input values."}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: Mathematical library loading exceptions.
- **Impact**: Operational exception or system failures.
- **Resolution**: Use pandas-ta wrappers or check system binary paths to ensure dependencies are properly linked.


