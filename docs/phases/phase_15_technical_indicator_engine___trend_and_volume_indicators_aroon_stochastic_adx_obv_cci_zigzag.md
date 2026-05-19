# Phase 15: Technical Indicator Engine - Trend and Volume Indicators (Aroon, Stochastic, ADX, OBV, CCI, ZigZag)

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 15** of the StockAI Platform.

### Core Goals
- Implement: Develop and store advanced trend strength, flow oscillators, and swing pivot markers.
- Satisfy the following specific requirements:
- Implement Stochastic indicators (K and D parameters).
- Calculate On-Balance Volume (OBV) and Average Directional Index (ADX) metrics.
- Calculate CCI and detect ZigZag swing turning points.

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

### Function 1: `compute_adx(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.DataFrame`
- **Parameters**: high/low/close price series; period lookback parameters.
- **Return Type**: pd.DataFrame - ADX trend strength indicator values.
- **Purpose & Logic**: Calculates Average Directional Index (ADX) along with Positive/Negative Directional Indicators (+DI, -DI).



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_15.py](file:///d:/Stock%20Market/tests/unit/test_phase_15.py)
  - Assert the following conditions:
  - Confirm OBV calculations correctly accumulate or deplete volume based on relative close directions.
- Verify ZigZag pivot points align with historical structural high/low peaks.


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
`{"level": "INFO", "msg": "ADX indicators compiled. Average trend strength measured: 28.5 (Strong Trend)"}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "ERROR", "msg": "ZigZag computation failed. Maximum recursion limits hit on peak-finding routine."}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: DivByZero failures when analyzing stable, zero-volume price series.
- **Impact**: Operational exception or system failures.
- **Resolution**: Add micro-epsilon value offsets (`+ 1e-9`) to divisions calculations to prevent system division-by-zero failures.


