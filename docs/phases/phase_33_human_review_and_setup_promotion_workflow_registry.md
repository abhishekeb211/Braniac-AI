# Phase 33: Human Review & Setup Promotion Workflow Registry

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 33** of the StockAI Platform.

### Core Goals
- Implement: Establish manual governance gates for promoting setup templates to active tracking.
- Satisfy the following specific requirements:
- Track setup promotions status lifecycle: `draft` -> `tested` -> `reviewed` -> `approved` -> `active` -> `retired`.
- Prevent setup templates from entering active watchlists until `HumanApproval` is set to `approved`.
- Secure manual promotion actions behind authorization scope checks.

---

## 2. Planning & Architecture
This component is organized as part of **Stage 9: Realistic Cost Models, Performance Metrics & Walk-Forward Validation**.

### Data Flow Diagram
```text
Source Trigger ──> [Function Processing] ──> [Quality Gates / Validation Check] ──> Database Write (hypertables)
                                            ├──> Security Audit Trail Logged
                                            └──> Prometheus Operational Metrics Scraped
```

---

## 3. Function & Database Specifications

For each core software component implemented in this phase, the following logical signatures and schema maps are defined:

### Function 1: `promote_setup_template(db: Session, template_name: str, admin_user: str) -> bool`
- **Parameters**: db context; template_name: strategy template; admin_user: credentials.
- **Return Type**: bool - True if setup status is successfully updated to 'active', False otherwise.
- **Purpose & Logic**: Promotes setup templates from tested to active watchlists after verifying approvals.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_33.py](file:///d:/Stock%20Market/tests/unit/test_phase_33.py)
  - Assert the following conditions:
  - Attempt generating active watchlist signals using an unapproved setup and assert the pipeline blocks execution.
- Confirm setup promotion events and audit metadata are successfully logged to `audit_logs` table.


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
`{"level": "INFO", "msg": "Setup template promoted. Strategy 'DoubleBottom' set to ACTIVE by Admin 'Abhis'"}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "WARN", "msg": "Promotion denied. User lacks necessary credentials or required scopes."}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: Setups are promoted to active tracking without verifying backtest metrics.
- **Impact**: Operational exception or system failures.
- **Resolution**: Enforce database-level checks requiring backtest runs logs to be linked to setups before promotion approvals.


