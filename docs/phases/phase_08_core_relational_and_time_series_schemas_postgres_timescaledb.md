# Phase 08: Core Relational and Time-Series Schemas (Postgres/TimescaleDB)

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 08** of the StockAI Platform.

### Core Goals
- Implement: Build the foundational timeseries data schemas designed for rapid queries over millions of bars.
- Satisfy the following specific requirements:
- Set up primary schemas (assets, data source audits, quality logs, indicators).
- Execute migrations converting `ohlcv_bars`, `technical_indicators`, and `pattern_events` into hypertables.
- Create index definitions tracking symbol, interval, and timestamps.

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

### Function 1: `TimescaleDB Hypertable DDL Specification`
- **Parameters**: Alembic schema structures.
- **Return Type**: PostgreSQL relational partitioning layouts.
- **Purpose & Logic**: Converts table structures into optimized time-series chunks.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_08.py](file:///d:/Stock%20Market/tests/unit/test_phase_08.py)
  - Assert the following conditions:
  - Verify migration success: run query `SELECT * FROM timescaledb_information.hypertables` and check registered tables.
- Attempt inserting duplicate symbol/interval/timestamp combinations and assert database raises UniqueConstraint violations.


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
`{"level": "INFO", "msg": "Alembic migrations completed. Hypertable ohlcv_bars partitioned by 'time'."}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "CRITICAL", "msg": "Migration failed. Cannot convert table containing duplicate unique constraint combinations."}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: Hypertable creation fails because database lacks TimescaleDB plugins.
- **Impact**: Operational exception or system failures.
- **Resolution**: Check Docker configurations to confirm you are using compatible images (e.g. `timescale/timescaledb:latest-pg16`) containing active timeseries extensions.


