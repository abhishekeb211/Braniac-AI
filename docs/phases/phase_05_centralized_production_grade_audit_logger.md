# Phase 05: Centralized Production-Grade Audit Logger

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 05** of the StockAI Platform.

### Core Goals
- Implement: Track and store security-sensitive operational actions in an immutable database table for data lineage auditing.
- Satisfy the following specific requirements:
- Maintain an `audit_logs` database table.
- Log user identity, execution timestamp, source IP, entity identifiers, and specific event outcome.
- Prevent edit/delete actions on audit logs through database trigger rules.

---

## 2. Planning & Architecture
This component is organized as part of **Stage 1: Core Framework, Security, and Sandboxing**.

### Data Flow Diagram
```text
Source Trigger ──> [Function Processing] ──> [Quality Gates / Validation Check] ──> Database Write (hypertables)
                                            ├──> Security Audit Trail Logged
                                            └──> Prometheus Operational Metrics Scraped
```

---

## 3. Function & Database Specifications

For each core software component implemented in this phase, the following logical signatures and schema maps are defined:

### Function 1: `log_audit_event(db: Session, user_id: int, action: str, entity_type: str, entity_id: str, payload: dict, outcome: str) -> AuditLog`
- **Parameters**: db: database session; user_id: calling user identity; action: event tag; entity metrics; payload parameters; outcome status.
- **Return Type**: AuditLog ORM instance logged to database schema.
- **Purpose & Logic**: Logs a validated operational action inside the centralized audit logs table.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_05.py](file:///d:/Stock%20Market/tests/unit/test_phase_05.py)
  - Assert the following conditions:
  - Trigger a protected admin function (e.g. manual backfill) and assert that a matching record is inserted into `audit_logs`.
- Attempt sending a DELETE query to the `audit_logs` table and assert that database policies raise permission failures.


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
`{"level": "INFO", "msg": "Audit event committed. Action: MODEL_PROMOTION. User ID: 12. Outcome: SUCCESS"}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "ERROR", "msg": "Audit logger failure. Transaction deadlock detected on audit_logs table write."}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: Database writing exceptions on audit logging.
- **Impact**: Operational exception or system failures.
- **Resolution**: Ensure audit logs run in isolated, autocommit transactions to prevent deadlock overlaps with concurrent parent threads.


