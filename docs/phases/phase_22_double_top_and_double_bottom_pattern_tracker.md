# Phase 22: Double Top and Double Bottom Pattern Tracker

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 22** of the StockAI Platform.

### Core Goals
- Implement: Detect structural double-reversal regions by linking consecutive swing pivot coordinates.
- Satisfy the following specific requirements:
- Connect pivot points and verify necklines and resistance/support boundaries.
- Support status categorization: `forming` or `confirmed` breakout.
- Store breakout, invalidation, and targets levels in pattern events.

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

### Function 1: `detect_double_reversals(db: Session, asset_id: int, swings: pd.DataFrame) -> List[PatternEvent]`
- **Parameters**: db session; asset_id metrics; swings database output dataframes.
- **Return Type**: List[PatternEvent] - Set of double top/bottom pattern profiles.
- **Purpose & Logic**: Analyzes consecutive swing points to detect Double Top or Double Bottom patterns.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_22.py](file:///d:/Stock%20Market/tests/unit/test_phase_22.py)
  - Assert the following conditions:
  - Verify that a double top pattern containing two peaks at similar price levels is successfully detected.
- Confirm pattern invalidation is triggered if prices exceed invalidation limits before breakout confirmation.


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
`{"level": "INFO", "msg": "Double Bottom detected on INFOSYS. Status: FORMING. Neckline: 1420.0"}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "ERROR", "msg": "Pattern tracking failure. Inconsistent timeseries data format on input."}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: Double tops are missed because the two peaks contain minor price discrepancies.
- **Impact**: Operational exception or system failures.
- **Resolution**: Add percentage tolerance parameters (e.g., 1.5% ATR variance) to allow peak matching within realistic price boundaries.


