# Phase 34: SSRF-Protected News & Announcements Crawler

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 34** of the StockAI Platform.

### Core Goals
- Implement: Establish secure crawl networks with SSRF protections to fetch company filings and news stories.
- Satisfy the following specific requirements:
- Implement strict host allowlists checking connection targets.
- Block request targets mapping to localhost, internal networks, or cloud metadata ports.
- Validate DNS targets dynamically before opening socket feeds.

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

### Function 1: `secure_get_feed(url: str) -> bytes`
- **Parameters**: url: str - Target URL to retrieve data from.
- **Return Type**: bytes - Target raw response body parameters.
- **Purpose & Logic**: Resolves target DNS, runs SSRF protection validations, and retrieves safe HTTP feeds.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_34.py](file:///d:/Stock%20Market/tests/unit/test_phase_34_36.py)
  - Assert the following conditions:
  - Attempt to fetch internal URL parameters (e.g. `http://localhost:5432` or `http://169.254.169.254`) and verify requests are blocked.
- Confirm that approved external URLs proceed through crawling workflows without blocks.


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
`{"level": "INFO", "msg": "DNS verification passed. Safe host resolved: moneycontrol.com (203.0.113.12)"}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "CRITICAL", "msg": "SSRF BLOCK: Blocked request to private IP range. Input URL: http://localhost:85"}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: Requests fail because external targets utilize dynamic CDNs with changing IPs.
- **Impact**: Operational exception or system failures.
- **Resolution**: Resolve external targets using local secure DNS endpoints before executing safety IP checks.


