# Phase 07: UTC Timestamp Normalization & Double-Timestamp Model

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 07** of the StockAI Platform.

### Core Goals
- Implement: Maintain database consistency and eliminate look-ahead bugs through strict timezone conversions.
- Satisfy the following specific requirements:
- Enforce standard UTC conversions across all database fields.
- Track double timestamps: `source_timestamp` (local market session hours) and `fetch_timestamp` (actual ingestion run).
- Record `signal_available_at` indicating precise moment calculations are completed in UTC.

---

## 2. Planning & Architecture
This component is organized as part of **Stage 2: Market Calendars, Timezones, and Data Foundations**.

### Data Flow Diagram
```text
Source Trigger ──> [Function Processing] ──> [Quality Gates / Validation Check] ──> Database Write (hypertables)
                                            ├──> Security Audit Trail Logged
                                            └──> Prometheus Operational Metrics Scraped
```

---

## 3. Function & Database Specifications

For each core software component implemented in this phase, the following logical signatures and schema maps are defined:

### Function 1: `normalize_to_utc(dt: datetime) -> datetime`
- **Parameters**: dt: datetime - Naive or timezone-aware datetime instance.
- **Return Type**: datetime - UTC normalized timezone-aware datetime instance.
- **Purpose & Logic**: Standardizes timezone formats across incoming data structures.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_07.py](file:///d:/Stock%20Market/tests/unit/test_phase_07.py)
  - Assert the following conditions:
  - Assert that any naïve datetimes injected are automatically rejected or safely converted.
- Verify that `signal_available_at` is always strictly greater than or equal to the closing price timestamp.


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
`{"level": "INFO", "msg": "Normalized input datetime to UTC. Offset applied: +05:30 (IST)"}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "ERROR", "msg": "Timestamp validation failed. Signal availability timestamp represents a moment in the future."}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: `ValueError: Not timezone aware datetime.`
- **Impact**: Operational exception or system failures.
- **Resolution**: Utilize `pytz` or Python's native `zoneinfo` module to explicitly attach UTC markers before committing records.


