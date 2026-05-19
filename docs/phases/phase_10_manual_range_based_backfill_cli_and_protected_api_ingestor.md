# Phase 10: Manual Range-Based Backfill CLI & Protected API Ingestor

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 10** of the StockAI Platform.

### Core Goals
- Implement: Create administrative command utilities to load historical price ranges cleanly.
- Satisfy the following specific requirements:
- Develop a standalone CLI script parsing dates, symbols, and exchanges.
- Enforce chunked queries to optimize memory utilization when loading multi-year spans.
- Enforce data quality validation pipelines over historical blocks.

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

### Function 1: `backfill_ohlcv_range(symbol: str, start_date: datetime, end_date: datetime) -> int`
- **Parameters**: symbol: target asset identifier; start_date/end_date: range parameters.
- **Return Type**: int - Count of historical bars successfully loaded and verified.
- **Purpose & Logic**: Administrative interface to populate timeseries ranges for a symbol.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_10.py](file:///d:/Stock%20Market/tests/unit/test_phase_10.py)
  - Assert the following conditions:
  - Run CLI: `python [scripts/backfill_ohlcv.py](file:///d:/Stock%20Market/scripts/backfill_ohlcv.py) --symbol IN_EQ_TCS --days 365`. Confirm 365 bars are verified.
- Assert that overlapping duplicate bars are ignored during ingestion without raising database writing errors.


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
`{"level": "INFO", "msg": "Backfill completed. TCS loaded. 365 bars processed in 4.2 seconds."}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "ERROR", "msg": "Backfill range blocked. Start date cannot exceed current local system time parameters."}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: `IntegrityError: Unique constraint violation on symbol insertion.`
- **Impact**: Operational exception or system failures.
- **Resolution**: Use `ON CONFLICT DO NOTHING` statements or check existence arrays before committing SQL insert rows.


