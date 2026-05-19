# Phase 17: Multi-Level Data Quality Check Engine (OHLCV Validation)

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 17** of the StockAI Platform.

### Core Goals
- Implement: Validate incoming EOD pricing data to ensure system only acts on clean, complete historical series.
- Satisfy the following specific requirements:
- Validate candle completeness and verify there are no duplicate entries.
- Verify pricing relationships: Open/Close bounds must lie within High/Low ranges.
- Flag high volume anomalies or abnormal price spikes.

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

### Function 1: `validate_ohlcv_quality(ohlcv: pd.DataFrame) -> dict`
- **Parameters**: ohlcv: pd.DataFrame - Target historical OHLCV pricing dataframe to validate.
- **Return Type**: dict - Quality parameters containing status and list of parsed warnings.
- **Purpose & Logic**: Validates pricing variables in dataframes and flags structural outliers.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_17.py](file:///d:/Stock%20Market/tests/unit/test_phase_17.py)
  - Assert the following conditions:
  - Inject a mock bar containing invalid price ranges (High < Low) and verify the validator catches the anomaly.
- Assert that incomplete sessions are successfully identified and flagged as 'incomplete'.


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
`{"level": "INFO", "msg": "Data quality validation complete for symbol AAPL. Status: CLEAN"}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "WARN", "msg": "Validation warnings logged for symbol BTC. Issues: Abnormal Volume Spike (Ratio: 12.5x)"}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: Data quality runs timing out during validations of multi-year series.
- **Impact**: Operational exception or system failures.
- **Resolution**: Implement daily rolling validation checks to only inspect newly ingested bars during regular daily runs.


