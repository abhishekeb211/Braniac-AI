# Phase 16: Derived Features Pre-calculator Engine

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 16** of the StockAI Platform.

### Core Goals
- Implement: Pre-calculate and store composite indicators to optimize system performance and reduce query latency.
- Satisfy the following specific requirements:
- Store features in a dedicated table to support fast queries.
- Pre-compute distance ratios (e.g. distance to 50/200 SMAs) and volatility indexes.
- Pre-compute volume change ratios and Bollinger bandwidth expansions.

---

## 2. Planning & Architecture
This component is organized as part of **Stage 4: Data Quality Validation and Signal Blocking Engine**.

### Data Flow Diagram
```text
Source Trigger ──> [Function Processing] ──> [Quality Gates / Validation Check] ──> Database Write (hypertables)
                                            ├──> Security Audit Trail Logged
                                            └──> Prometheus Operational Metrics Scraped
```

---

## 3. Function & Database Specifications

For each core software component implemented in this phase, the following logical signatures and schema maps are defined:

### Function 1: `build_wide_features(db: Session, asset_id: int, date: datetime) -> dict`
- **Parameters**: db: session; asset_id: target asset; date: target computation date.
- **Return Type**: dict - Multi-key feature mapping matching target database schemas.
- **Purpose & Logic**: Calculates and returns a wide feature dictionary row ready for insertion.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_16.py](file:///d:/Stock%20Market/tests/unit/test_phase_16.py)
  - Assert the following conditions:
  - Verify that pre-computed feature values match their calculated component parts.
- Confirm feature store query responses complete within low latency limits (e.g. < 10ms).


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
`{"level": "INFO", "msg": "Pre-calculated features for asset 4 on 2026-05-07. Features parsed: 32."}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "ERROR", "msg": "Feature building skipped. Component technical indicators are not fully computed yet."}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: DB write performance bottlenecks during batch feature updates.
- **Impact**: Operational exception or system failures.
- **Resolution**: Group features inside transaction sessions and insert records using SQL batch operations.


