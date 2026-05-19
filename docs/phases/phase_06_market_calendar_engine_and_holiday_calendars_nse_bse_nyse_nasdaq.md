# Phase 06: Market Calendar Engine & Holiday Calendars (NSE, BSE, NYSE, NASDAQ)

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 06** of the StockAI Platform.

### Core Goals
- Implement: Ensure ingestion runners parse schedules relative to specific stock exchanges' trading calendars.
- Satisfy the following specific requirements:
- Interface `pandas_market_calendars` library wrappers for Indian (NSE/BSE) and US (NYSE/NASDAQ) markets.
- Cache holiday events and half-day configurations in helper schemas.
- Implement session checks to bypass processing runs during closed holidays.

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

### Function 1: `is_trading_day(symbol: str, date: datetime) -> bool`
- **Parameters**: symbol: target symbol to identify market; date: target datetime instance to check.
- **Return Type**: bool - True if exchange is open for full or partial sessions, False if closed holiday/weekend.
- **Purpose & Logic**: Evaluates calendar constraints for target assets to prevent holiday ingestion checks.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_06.py](file:///d:/Stock%20Market/tests/unit/test_phase_06.py)
  - Assert the following conditions:
  - Test holiday checks: query Christmas or New Year date inputs and assert that the method returns False.
- Validate half-day checks: query expected dates and confirm returned session boundaries match hours constraints.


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
`{"level": "INFO", "msg": "Holiday check completed. Date 2026-12-25 is Christmas. Ingestion run bypassed."}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "ERROR", "msg": "Failed parsing calendar data. pandas_market_calendars connection failure."}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: Missing index bounds or invalid symbol mapping.
- **Impact**: Operational exception or system failures.
- **Resolution**: Verify symbol mapping patterns map correctly to designated country/exchange groups in asset metadata tables.


