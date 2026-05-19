# Phase 28: Setup Validation Schemas & Hard Rejection Rules

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 28** of the StockAI Platform.

### Core Goals
- Implement: Establish schema validation filters to reject setups that do not meet risk requirements.
- Satisfy the following specific requirements:
- Reject setups missing entry, stop loss, or target parameters.
- Reject setups if the risk-reward ratio (RRR) is lower than 1:1.5.
- Automatically filter out duplicate or conflicting setup candidates.

---

## 2. Planning & Architecture
This component is organized as part of **Stage 8: Risk-Reward, Sizing & Point-in-Time Backtesting Engine**.

### Data Flow Diagram
```text
Source Trigger ──> [Function Processing] ──> [Quality Gates / Validation Check] ──> Database Write (hypertables)
                                            ├──> Security Audit Trail Logged
                                            └──> Prometheus Operational Metrics Scraped
```

---

## 3. Function & Database Specifications

For each core software component implemented in this phase, the following logical signatures and schema maps are defined:

### Function 1: `validate_setup(setup: TradingSetup) -> Tuple[bool, str]`
- **Parameters**: setup: TradingSetup - The target trading setup candidate to validate.
- **Return Type**: Tuple[bool, str] - True and status message if setup is valid; False and reason if invalid.
- **Purpose & Logic**: Applies validation schemas and hard rejection filters to trading setups.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_28.py](file:///d:/Stock%20Market/tests/unit/test_phase_28_29.py)
  - Assert the following conditions:
  - Inject a setup with a low risk-reward ratio (e.g. 1:1.1) and verify that the validation engine successfully rejects it.
- Verify that a setup missing a stop loss is automatically rejected by validation schemas.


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
`{"level": "INFO", "msg": "Setup validation passed. RRR: 1:2.1. Status promoted: VALIDATED"}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "WARN", "msg": "Setup validation rejected. RRR: 1:1.2 is below the minimum threshold (1:1.5)."}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: Floating point precision errors skewing risk-reward ratio validations.
- **Impact**: Operational exception or system failures.
- **Resolution**: Round computed risk-reward ratios to two decimal places before applying validation filters.


