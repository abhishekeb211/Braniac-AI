# Phase 35: Fair-Use News Processor and Deduplicator

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 35** of the StockAI Platform.

### Core Goals
- Implement: Parse news stories safely, enforcing metadata-only storage models to comply with copyright guidelines.
- Satisfy the following specific requirements:
- Ingest headlines and URL sources without storing full article text.
- Enforce copyright metadata labels (`rss_allowed`, `metadata_only`).
- Deduplicate news stories using text similarity hash algorithms.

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

### Function 1: `process_news(headline: str, url: str) -> Tuple[bool, int]`
- **Parameters**: headline/url parameters.
- **Return Type**: Tuple[bool, int] - True and news_id if unique; False and duplicate_id if duplicate.
- **Purpose & Logic**: Validates and deduplicates incoming news metadata, saving unique events.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_35.py](file:///d:/Stock%20Market/tests/unit/test_phase_34_36.py)
  - Assert the following conditions:
  - Feed two similar headlines (e.g. 'RIL Earnings Rise 10%' and 'RIL Q4 Net Profit up 10%') and verify the deduplicator flags them.
- Assert that full article content fields are blocked from database storage.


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
`{"level": "INFO", "msg": "Headline deduplication pass. Headline 'TCS Q4' flagged as duplicate. Ingestion skipped."}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "ERROR", "msg": "Deduplication check failed. Database connection pool error during lookup queries."}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: Ingesting excessive duplicate news events on identical corporate announcements.
- **Impact**: Operational exception or system failures.
- **Resolution**: Match story timestamps and calculate similarity scores over symbol sets to isolate and skip duplicates.


