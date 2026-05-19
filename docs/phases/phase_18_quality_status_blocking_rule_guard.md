# Phase 18: Quality-Status Blocking Rule Guard

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 18** of the StockAI Platform.

### Core Goals
- Implement: Implement a gating decorator to prevent downstream pipelines from running if data quality issues are detected.
- Satisfy the following specific requirements:
- Establish data quality status tags: `clean`, `warning`, `failed`, `stale`, `adjustment_pending`.
- Create a decorator gating downstream signal generation.
- Block actions if quality tags reflect `failed`, `stale`, or `adjustment_pending` statuses.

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

### Function 1: `gate_signal_generation(func: Callable) -> Callable`
- **Parameters**: func: Callable - The signal generation pipeline entry point function.
- **Return Type**: Callable - Gated signal generation wrapper function.
- **Purpose & Logic**: Checks the target asset's data quality status before allowing signal generation runs.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_18.py](file:///d:/Stock%20Market/tests/unit/test_phase_18.py)
  - Assert the following conditions:
  - Trigger a mock signal evaluation for a stale asset and assert that the process is blocked with a quality warning.
- Verify that clean assets proceed through signal generation workflows without any blocks.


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
`{"level": "INFO", "msg": "Data validation passed. Signal generation allowed for asset RELIANCE."}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "ERROR", "msg": "SIGNAL GENERATION BLOCKED. Asset TCS matches status: STALE. Ingestion checks required."}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: Signals bypass gating decorator during concurrent task runs.
- **Impact**: Operational exception or system failures.
- **Resolution**: Check decorator implementation details to confirm state checking queries always execute in real-time.


