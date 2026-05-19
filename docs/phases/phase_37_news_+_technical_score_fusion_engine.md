# Phase 37: News + Technical Score Fusion Engine

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 37** of the StockAI Platform.

### Core Goals
- Implement: Incorporate sentiment overlay scores to adjust active trading setup ratings.
- Satisfy the following specific requirements:
- Combine technical scores with news sentiment ratios.
- Identify event risk periods (e.g., ahead of major earnings releases) and apply score adjustments.
- Automatically downgrade setup ratings if contradictory news indicators are active.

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

### Function 1: `fuse_scores(setup: TradingSetup, news_score: float) -> float`
- **Parameters**: setup: TradingSetup - Technical playbook target; news_score: decimal sentiment value.
- **Return Type**: float - Adjusted composite score.
- **Purpose & Logic**: Calculates adjusted composite scores by combining technical indicators and sentiment metrics.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_37.py](file:///d:/Stock%20Market/tests/unit/test_phase_37_38.py)
  - Assert the following conditions:
  - Verify score adjustments: confirm a bullish setup is downgraded if negative earnings news is registered.
- Confirm setup is flagged with an 'Event Risk' alert when executing checks within 3 days of earnings dates.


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
`{"level": "INFO", "msg": "Score fusion complete. Setup 12 composite adjusted: 5.4 -> 3.2. (Downgrade: Adverse News)"}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "ERROR", "msg": "Fusion bypassed. Failed to retrieve company calendar schedules."}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: Setups are downgraded on old, stale news headlines.
- **Impact**: Operational exception or system failures.
- **Resolution**: Implement decay functions in the sentiment aggregator to ignore news events older than 48 hours.


