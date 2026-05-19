# Phase 24: Advanced Geometric Patterns Engine (Head & Shoulders, Wedges, Pennants)

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 24** of the StockAI Platform.

### Core Goals
- Implement: Implement advanced multi-pivot geometric chart pattern detection.
- Satisfy the following specific requirements:
- Detect Head and Shoulders (and Inverse variations), Triple Tops/Bottoms, and Rounding Bottoms.
- Detect Rising/Falling Wedges, Cup and Handle patterns, and Pennants.
- Check geometric symmetry and track quality scores.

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

### Function 1: `detect_advanced_patterns(ohlcv: pd.DataFrame, swings: pd.DataFrame) -> List[PatternEvent]`
- **Parameters**: ohlcv: price dataframe; swings: pivot metadata dataframe.
- **Return Type**: List[PatternEvent] - Detected advanced geometric pattern logs.
- **Purpose & Logic**: Scans pivot points to locate head and shoulders, wedges, or cup and handle configurations.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_24.py](file:///d:/Stock%20Market/tests/unit/test_phase_24.py)
  - Assert the following conditions:
  - Verify H&S validation checks: confirm shoulders are located at similar heights and below the middle head.
- Confirm pattern invalidation is triggered if prices breach neckline levels in the wrong direction.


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
`{"level": "INFO", "msg": "Head & Shoulders pattern detected on AAPL. Symmetry rating: 89%"}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "ERROR", "msg": "Advanced pattern calculations failed. System timeout during multi-point pivot matching."}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: High computational latency when checking multi-point combinations over large histories.
- **Impact**: Operational exception or system failures.
- **Resolution**: Limit geometric pattern checks to only process the latest 5-10 swing pivots in active series.


