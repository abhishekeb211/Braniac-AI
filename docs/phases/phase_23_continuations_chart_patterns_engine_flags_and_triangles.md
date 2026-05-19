# Phase 23: Continuations Chart Patterns Engine (Flags & Triangles)

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 23** of the StockAI Platform.

### Core Goals
- Implement: Extract continuation and breakout configurations from price consolidation zones.
- Satisfy the following specific requirements:
- Fit trendlines to support and resistance levels to identify Triangles (Ascending, Descending, Symmetrical).
- Track Bull and Bear Flag setups with channel fitting models.
- Require volume decay during consolidation and spikes during breakouts.

---

## 2. Planning & Architecture
This component is organized as part of **Stage 6: Geometric Chart Pattern Detection Engine**.

### Data Flow Diagram
```text
Source Trigger ──> [Function Processing] ──> [Quality Gates / Validation Check] ──> Database Write (hypertables)
                                            ├──> Security Audit Trail Logged
                                            └──> Prometheus Operational Metrics Scraped
```

---

## 3. Function & Database Specifications

For each core software component implemented in this phase, the following logical signatures and schema maps are defined:

### Function 1: `detect_continuations(ohlcv: pd.DataFrame, swings: pd.DataFrame) -> List[PatternEvent]`
- **Parameters**: ohlcv series; swing coordinates dataframes.
- **Return Type**: List[PatternEvent] - Set of continuation patterns.
- **Purpose & Logic**: Identifies triangle and flag consolidation patterns.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_23.py](file:///d:/Stock%20Market/tests/unit/test_phase_23.py)
  - Assert the following conditions:
  - Verify that converging trendlines containing a series of lower highs and higher lows are identified as a symmetrical triangle.
- Verify volume confirmation: confirm breakout is only flagged if breakout candle volume exceeds baseline volume averages.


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
`{"level": "INFO", "msg": "Bull Flag confirmed on MSFT. Breakout volume spike: 2.1x normal"}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "WARN", "msg": "Triangle breakout invalid. Price drifted sideways without volume confirmation."}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: Linear regressions calculations crash on vertical or zero-change price series.
- **Impact**: Operational exception or system failures.
- **Resolution**: Catch standard division-by-zero or math errors and return empty pattern lists safely.


