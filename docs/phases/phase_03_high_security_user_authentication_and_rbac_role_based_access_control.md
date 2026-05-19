# Phase 03: High-Security User Authentication & RBAC (Role-Based Access Control)

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 03** of the StockAI Platform.

### Core Goals
- Implement: Establish a secure user authentication layer using JSON Web Tokens (JWT) and scope-based permissions gating.
- Satisfy the following specific requirements:
- Define User models storing cryptographically hashed password keys (via bcrypt).
- Generate signed JWT authorization tokens containing expiration times and access scope parameters.
- Define roles: admin, user, and read-only.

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

### Function 1: `generate_jwt_token(data: dict, expires_delta: timedelta = None) -> str`
- **Parameters**: data: dict - payload details including username and assigned scope; expires_delta: custom lifetime parameters.
- **Return Type**: str - Base64 encoded signed JWT signature string.
- **Purpose & Logic**: Encodes user credentials and roles into a tamper-proof JWT token.

### Function 2: `verify_scopes(required_scopes: List[str]) -> Callable`
- **Parameters**: required_scopes: List[str] - List of strings matching access constraints required by router endpoints.
- **Return Type**: Callable - FastAPI dependency checker verifying scope compliance.
- **Purpose & Logic**: Enforces endpoints role limits by validating scopes parsed from request headers.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_03.py](file:///d:/Stock%20Market/tests/unit/test_phase_03.py)
  - Assert the following conditions:
  - Request endpoints requiring 'admin' scope with a 'read-only' token and verify a 403 Forbidden status is returned.
- Verify token expiry boundaries: confirm tokens automatically fail signature validations after lifespan ends.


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
`{"level": "INFO", "msg": "User authorized. Token verified with scopes: ['admin']. IP: 192.168.1.50"}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "WARN", "msg": "Authorization failed. Token signature invalid. IP: 203.0.113.12"}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: `JWTClaimsError: Token signature expired.`
- **Impact**: Operational exception or system failures.
- **Resolution**: Request a refresh token or log in again to acquire a fresh JWT token with a valid signature lifespan.


