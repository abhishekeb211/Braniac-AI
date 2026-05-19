# Phase 12: Historical Price backward-Adjustment Engine

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 12** of the StockAI Platform.

### Core Goals
- Implement: Recalculate historical pricing data based on corporate actions to ensure chart indicators represent clean trend series.
- Satisfy the following specific requirements:
- Adjust past candles dynamically backwards when a stock split is applied.
- Track unadjusted data values in audit logs.
- Trigger indicators recomputation workflows over the modified timelines.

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

### Function 1: `apply_backward_adjustments(db: Session, asset_id: int, split_ratio: float) -> int`
- **Parameters**: db: session context; asset_id: target asset; split_ratio: decimal adjustment multiplier.
- **Return Type**: int - Count of historical candle bars successfully adjusted and rewritten.
- **Purpose & Logic**: Applies a backward adjustment multiplier across an asset's historical pricing table.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_12.py](file:///d:/Stock%20Market/tests/unit/test_phase_12.py)
  - Assert the following conditions:
  - Verify adjustment: insert sample prices (e.g., Close = 100), apply a 2:1 split, and assert past prices reflect 50.
- Check indicators re-calculation triggers and verify that indicator values update to reflect the adjusted price series.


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
`{"level": "INFO", "msg": "Price adjustment complete. Adjusted 1200 rows for asset 4."}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "CRITICAL", "msg": "Adjustment failed. Database lock error while updating historical bars."}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: Mathematical indicator data skew due to missing price adjustments.
- **Impact**: Operational exception or system failures.
- **Resolution**: Check that indicator computation pipelines use `adjusted_close` rather than raw unadjusted closing prices.


