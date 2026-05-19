# Phase 04: Private Container Hardening & Reverse Proxy Setup

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 04** of the StockAI Platform.

### Core Goals
- Implement: Enforce proxy boundaries and API headers filtering to isolate administrative dashboards.
- Satisfy the following specific requirements:
- Route external traffic through Nginx/Traefik reverse proxy boundaries.
- Inject strict basic authentication configurations on Flower, MLflow, and internal storage consoles.
- Apply secure headers (X-Frame-Options, CORS whitelist controls) across API endpoints.

---

## 2. Planning & Architecture
This component is organized as part of **Stage 1: Core Framework, Security, and Sandboxing**.

### Data Flow Diagram
```text
Source Trigger ──> [Function Processing] ──> [Quality Gates / Validation Check] ──> Database Write (hypertables)
                                            ├──> Security Audit Trail Logged
                                            └──> Prometheus Operational Metrics Scraped
```

---

## 3. Function & Database Specifications

For each core software component implemented in this phase, the following logical signatures and schema maps are defined:

### Function 1: `Reverse Proxy Middleware Mapping`
- **Parameters**: N/A - Configured in reverse proxy proxying rules.
- **Return Type**: Insulated HTTP stream routing policies.
- **Purpose & Logic**: Ensures direct external access to databases or internal control consoles is completely blocked.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_04.py](file:///d:/Stock%20Market/tests/unit/test_phase_04.py)
  - Assert the following conditions:
  - Attempt connecting to MLflow or Flower ports directly from an external device and confirm timeout blocks connection.
- Verify CORS constraints: execute cross-origin requests from an unapproved domain and assert that browser blocks response.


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
`{"level": "INFO", "msg": "Proxy routing mapped. CORS pre-flight approved for: https://dashboard.stockai.local"}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "WARN", "msg": "CORS request rejected. Origin not whitelisted: http://malicious-site.com"}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: `CORS Policy Blocked: Origin http://localhost:3000 is not allowed.`
- **Impact**: Operational exception or system failures.
- **Resolution**: Update standard whitelists in setting settings schemas (`CORS_ALLOWED_ORIGINS`) to include your local deployment host origins.


