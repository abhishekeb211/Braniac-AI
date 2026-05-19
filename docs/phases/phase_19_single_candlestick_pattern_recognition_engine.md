# Phase 19: Single-Candlestick Pattern Recognition Engine

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 19** of the StockAI Platform.

### Core Goals
- Implement: Detect structural single-session candle patterns representing potential market reversals.
- Satisfy the following specific requirements:
- Program detectors for Hammer, Inverted Hammer, Shooting Star, and Hanging Man.
- Detect standard Doji patterns, Dragonfly/Gravestone Doji variations, Spinning Tops, and Marubozu candles.
- Require prior trend context to filter out false pattern signals.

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

### Function 1: `detect_single_candlestick(ohlcv: pd.DataFrame) -> List[dict]`
- **Parameters**: ohlcv: pd.DataFrame - DataFrame containing Open, High, Low, Close, and Volume columns.
- **Return Type**: List[dict] - List of matching pattern dict profiles containing timestamp, pattern type, and confidence parameters.
- **Purpose & Logic**: Scans historical pricing data to detect valid single-candlestick patterns.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_19.py](file:///d:/Stock%20Market/tests/unit/test_phase_19.py)
  - Assert the following conditions:
  - Verify that mock hammer bars with long lower wicks and small bodies are successfully detected.
- Assert that hammer patterns detected in neutral consolidation phases are ignored by trend validation checks.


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
`{"level": "INFO", "msg": "Single candlestick detector complete. Pattern detected: Hammer on AAPL"}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "ERROR", "msg": "Single candlestick scanner failed. Missing price column: Volume."}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: Small, insignificant candles triggering incorrect pattern detections.
- **Impact**: Operational exception or system failures.
- **Resolution**: Implement ATR thresholds requiring candle body or wick lengths to exceed minimum baseline volatility values.


