# Phase 36: LLM-Based Sentiment & Event Impact Classifier

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 36** of the StockAI Platform.

### Core Goals
- Implement: Develop secure LLM templates to categorize news events and determine sentiment profiles.
- Satisfy the following specific requirements:
- Implement instructions-data separation structures to mitigate prompt injection risks.
- Enforce output constraints using Pydantic schemas.
- Assign sentiment ratings and map events to standard categories (Earnings, splits, regulatory).

---

## 2. Planning & Architecture
This component is organized as part of **Stage 10: News Crawlers, Content Rights & LLM Sentiment Engine**.

### Data Flow Diagram
```text
Source Trigger ──> [Function Processing] ──> [Quality Gates / Validation Check] ──> Database Write (hypertables)
                                            ├──> Security Audit Trail Logged
                                            └──> Prometheus Operational Metrics Scraped
```

---

## 3. Function & Database Specifications

For each core software component implemented in this phase, the following logical signatures and schema maps are defined:

### Function 1: `classify_sentiment(headline: str) -> dict`
- **Parameters**: headline: str - Input news headline text to analyze.
- **Return Type**: dict - Sentiment and event parameters (sentiment: positive/negative/neutral, category: earnings/M&A).
- **Purpose & Logic**: Invokes prompt-hardened LLM calls to analyze news metadata.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_36.py](file:///d:/Stock%20Market/tests/unit/test_phase_34_36.py)
  - Assert the following conditions:
  - Verify classification logic: confirm positive announcements (e.g. 'Bonus Issue') receive positive sentiment ratings.
- Verify that injection attacks in headlines are filtered out and do not alter output formats.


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
`{"level": "INFO", "msg": "LLM Classification success. Headline: 'TCS Q4 Net Up'. Sentiment: Positive. Category: Earnings"}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "WARN", "msg": "LLM Output malformed. Attempting regex extraction fallbacks."}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: LLM outputs malformed JSON schemas under heavy prompt injection tries.
- **Impact**: Operational exception or system failures.
- **Resolution**: Wrap LLM calls inside schema-validation wrappers (e.g., Instructor) to guarantee outputs conform to strict formats.


