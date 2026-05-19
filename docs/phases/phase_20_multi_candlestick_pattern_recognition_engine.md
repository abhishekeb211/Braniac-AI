# Phase 20: Multi-Candlestick Pattern Recognition Engine

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 20** of the StockAI Platform.

### Core Goals
- Implement: Detect multi-session candlestick configurations representing potential reversal setups.
- Satisfy the following specific requirements:
- Detect Bullish and Bearish Engulfing patterns, Harami patterns, Piercing Lines, and Dark Cloud Covers.
- Detect Tweezer Tops/Bottoms, Morning/Evening Stars, Three White Soldiers/Black Crows, and Inside Bars.
- Verify volume configurations on breakout confirmation candles.

---

## 2. Planning & Architecture
This component is organized as part of **Stage 5: Candlestick Pattern Engine & Swing-Point Logic**.

### Data Flow Diagram
```text
Source Trigger ──> [Function Processing] ──> [Quality Gates / Validation Check] ──> Database Write (hypertables)
                                            ├──> Security Audit Trail Logged
                                            └──> Prometheus Operational Metrics Scraped
```

---

## 3. Function & Database Specifications

For each core software component implemented in this phase, the following logical signatures and schema maps are defined:

### Function 1: `detect_multi_candlestick(ohlcv: pd.DataFrame) -> List[dict]`
- **Parameters**: ohlcv: pd.DataFrame - Target price dataframes.
- **Return Type**: List[dict] - Collection of detected multi-candle pattern event logs.
- **Purpose & Logic**: Scans series records to extract multi-candle patterns.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_20.py](file:///d:/Stock%20Market/tests/unit/test_phase_20.py)
  - Assert the following conditions:
  - Verify that a bullish engulfing pattern containing a large secondary body swallowing a small primary body is successfully detected.
- Confirm morning star checks verify middle candles contain small bodies located below adjacent bars.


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
`{"level": "INFO", "msg": "Multi-candlestick scanner complete. Pattern: Bullish Engulfing on SBIN"}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "ERROR", "msg": "Multi-candlestick calculation failed. Input dataframe contains too few rows (minimum 3)."}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: False triggers due to wrong index referencing on boundary candles.
- **Impact**: Operational exception or system failures.
- **Resolution**: Check indexing loop coordinates to ensure offsets map correctly to sequence orders.


