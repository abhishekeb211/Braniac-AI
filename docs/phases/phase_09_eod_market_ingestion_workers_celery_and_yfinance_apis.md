# Phase 09: EOD Market Ingestion Workers (Celery & yfinance/APIs)

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 09** of the StockAI Platform.

### Core Goals
- Implement: Configure asynchronous workers scheduled to run nightly ingestion tasks automatically.
- Satisfy the following specific requirements:
- Develop nightly ingestion logic executing after market close boundaries.
- Track rates limits, socket connections, and fetch failures.
- Record stats: rows inserted, fetched, skipped, and audit details.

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

### Function 1: `trigger_eod_ingestion(market: str) -> dict`
- **Parameters**: market: str - Target exchange descriptor ('india' or 'us').
- **Return Type**: dict - Status parameters including row counts and database insertions.
- **Purpose & Logic**: Asynchronous task orchestration executing data ingestion workflow routines.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_09.py](file:///d:/Stock%20Market/tests/unit/test_phase_09.py)
  - Assert the following conditions:
  - Mock external API limits and check that retry logic executes with correct exponential backoff periods.
- Verify database entries: confirm data records match provider metrics.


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
`{"level": "INFO", "msg": "Ingestion completed. Symbol: US_EQ_AAPL. Rows fetched: 1. Rows written: 1."}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "ERROR", "msg": "Ingestion task failed. Connection timeout after 3 retries for symbol IN_EQ_RELIANCE."}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: Worker processes crash with ConnectionRefusedError.
- **Impact**: Operational exception or system failures.
- **Resolution**: Check Docker network mappings or confirm Celery connection strings match Redis server URI endpoints.


