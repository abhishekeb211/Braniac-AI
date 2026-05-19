# Phase 11: Corporate Action Database Tracker

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 11** of the StockAI Platform.

### Core Goals
- Implement: Keep track of adjustments events ensuring historical price datasets reflect standard capital changes.
- Satisfy the following specific requirements:
- Ingest split factors, dividend distributions, and bonuses from data sources.
- Log action specifics to `corporate_actions` database table.
- Enforce uniqueness validations matching asset identity, type, and dates.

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

### Function 1: `register_corporate_action(db: Session, action: ActionSchema) -> CorporateAction`
- **Parameters**: db: Database Session; action: Pydantic payload representing the action parameters.
- **Return Type**: CorporateAction ORM instance committed to database.
- **Purpose & Logic**: Stores a newly detected corporate action event in the database tracking registry.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_11.py](file:///d:/Stock%20Market/tests/unit/test_phase_11.py)
  - Assert the following conditions:
  - Inject a mock stock split (e.g. 10:1) and verify the event payload is successfully stored in `corporate_actions`.
- Verify duplicate checks block secondary registration attempts on identical execution dates.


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
`{"level": "INFO", "msg": "Corporate action registered. AAPL split 2:1 on 2026-06-01"}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "WARN", "msg": "Corporate action skipped. Event already registered for asset 12 on target date."}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: Invalid multiplier formatting from API parser.
- **Impact**: Operational exception or system failures.
- **Resolution**: Standardize parsed multipliers to floating decimal outputs before database serialization.


