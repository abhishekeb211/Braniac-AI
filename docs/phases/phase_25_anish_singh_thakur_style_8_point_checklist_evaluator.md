# Phase 25: Anish Singh Thakur-Style 8-Point Checklist Evaluator

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 25** of the StockAI Platform.

### Core Goals
- Implement: Implement the 8-point checklist scoring engine to evaluate setup candidate strength.
- Satisfy the following specific requirements:
- Checklist items: Trend, Structure, 200 EMA, S/R levels, Momentum, Entry Candle, Risk-Reward, Volume.
- Star rating rules: 0-2 (Reject), 3-4 (Watchlist only), 5-7 (Valid candidate), 8 (Super setup).
- Persist results in `checklist_result` JSONB column inside `trading_setups` table.

---

## 2. Planning & Architecture
This component is organized as part of **Stage 7: Trading Playbook Engine (Anish & Power of Stocks Styles)**.

### Data Flow Diagram
```text
Source Trigger ──> [Function Processing] ──> [Quality Gates / Validation Check] ──> Database Write (hypertables)
                                            ├──> Security Audit Trail Logged
                                            └──> Prometheus Operational Metrics Scraped
```

---

## 3. Function & Database Specifications

For each core software component implemented in this phase, the following logical signatures and schema maps are defined:

### Function 1: `evaluate_checklist(db: Session, asset_id: int, date: datetime) -> dict`
- **Parameters**: db: session context; asset_id: target asset; date: evaluation timestamp.
- **Return Type**: dict - JSON result of 8 metrics and assigned star ratings.
- **Purpose & Logic**: Runs the 8-point checklist evaluator and returns the composite checklist scores.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_25.py](file:///d:/Stock%20Market/tests/unit/test_phase_25.py)
  - Assert the following conditions:
  - Verify that a setup meeting all 8 criteria receives an 8-point score and a 'Super Setup' badge.
- Assert that setups matching fewer than 3 criteria are successfully rejected and blocked.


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
`{"level": "INFO", "msg": "Checklist evaluated. Score: 6/8. Star rating: 5 Stars. Status: VALIDATED"}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "ERROR", "msg": "Checklist evaluation aborted. Target EMA 200 values are missing."}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: Checklist returns incorrect values because S/R calculations are out of sync.
- **Impact**: Operational exception or system failures.
- **Resolution**: Ensure S/R levels are updated on a daily basis before triggering the playbook engine.


