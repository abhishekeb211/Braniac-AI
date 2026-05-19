# Phase 38: Composite Signal Explainer Engine

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 38** of the StockAI Platform.

### Core Goals
- Implement: Compile composite scores to generate explainable research signals.
- Satisfy the following specific requirements:
- Combine indicators, patterns, setups, backtests, and news scores.
- Compile detailed explanation blocks outlining evidence trails and rejection reasons.
- Log signal records and output rationale structures in JSON format.

---

## 2. Planning & Architecture
This component is organized as part of **Stage 11: Explainable Signal Generation & ML Ranking Engine**.

### Data Flow Diagram
```text
Source Trigger ──> [Function Processing] ──> [Quality Gates / Validation Check] ──> Database Write (hypertables)
                                            ├──> Security Audit Trail Logged
                                            └──> Prometheus Operational Metrics Scraped
```

---

## 3. Function & Database Specifications

For each core software component implemented in this phase, the following logical signatures and schema maps are defined:

### Function 1: `generate_signal(db: Session, asset_id: int) -> Signal`
- **Parameters**: db session; asset_id metrics.
- **Return Type**: Signal ORM instance complete with evidence logs.
- **Purpose & Logic**: Synthesizes indicators and setup variables to generate explainable signals.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_38.py](file:///d:/Stock%20Market/tests/unit/test_phase_37_38.py)
  - Assert the following conditions:
  - Verify that signals contain all mandatory fields (Symbol, timeframe, entry, SL, targets).
- Confirm signal is successfully rejected and logged as 'REJECT' if any safety checks fail.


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
`{"level": "INFO", "msg": "Signal generated. AAPL: BULLISH. Confidence: 84%. Evidence nodes: 4"}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "WARN", "msg": "Signal generated with REJECT. Reason: RRR (1:1.2) below the minimum threshold."}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: Signal generated with missing evidence profiles.
- **Impact**: Operational exception or system failures.
- **Resolution**: Enforce database-level schema constraints requiring evidence fields to contain non-null, valid JSON values.


