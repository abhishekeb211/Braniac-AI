# Phase 21: Geometric Swing-Point & Pivot Detection

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 21** of the StockAI Platform.

### Core Goals
- Implement: Develop localized swing high and low extraction models based on price pivot calculations.
- Satisfy the following specific requirements:
- Detect local highs and lows using custom lookback windows.
- Implement ATR filters to filter out insignificant minor fluctuations.
- Store pivot details in `chart_annotations` to enable visual chart overlays.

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

### Function 1: `detect_swing_points(ohlcv: pd.DataFrame, window: int = 5, atr_factor: float = 1.5) -> pd.DataFrame`
- **Parameters**: ohlcv series; window length; ATR volatility filter.
- **Return Type**: pd.DataFrame - Swing annotations containing high/low coordinates.
- **Purpose & Logic**: Finds major localized pivot points across historical price series.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_21.py](file:///d:/Stock%20Market/tests/unit/test_phase_21.py)
  - Assert the following conditions:
  - Assert that swing points identified are localized extremes within their respective window spans.
- Verify look-ahead safety: confirm latest swing points are only flagged as 'confirmed' after the lookback window closes.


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
`{"level": "INFO", "msg": "Swing pivots updated. Detected Swing High at 142.50 for asset 12"}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "ERROR", "msg": "Swing analysis failed. Calculation requires ATR indicators which are missing."}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: Swings updating in real-time display lag or look-ahead bugs.
- **Impact**: Operational exception or system failures.
- **Resolution**: Only flag pivots as confirmed once the lookback period has completed to prevent look-ahead bias.


