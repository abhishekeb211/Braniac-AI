# Phase 02: Environment Configuration Schemas & Hardened Safety Gate Validation

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 02** of the StockAI Platform.

### Core Goals
- Implement: Enforce application settings validation at boot time, creating a system crash if real-money trading is attempted.
- Satisfy the following specific requirements:
- Implement settings loading via Pydantic BaseSettings class.
- Validate configuration schemas against strict type definitions.
- Assert that `ENABLE_REAL_MONEY_TRADING` must never be true under any circumstance.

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

### Function 1: `validate_safety_gates(settings: Settings) -> None`
- **Parameters**: settings: Settings - The loaded configuration object containing parsed environment variables.
- **Return Type**: None. Throws non-catchable ValueError if safety assertions fail.
- **Purpose & Logic**: Hard gate validation checking critical safety parameters at startup.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_02.py](file:///d:/Stock%20Market/tests/unit/test_phase_02.py)
  - Assert the following conditions:
  - Write unit tests mocking [.env](file:///d:/Stock%20Market/.env) inputs with `ENABLE_REAL_MONEY_TRADING=true`.
- Verify that initializing the application immediately raises a ValueError and blocks any container execution.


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
`{"level": "INFO", "msg": "Safety gates verified. ENABLE_REAL_MONEY_TRADING is false. App initialization allowed."}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "CRITICAL", "msg": "SAFETY GATE BREACH: ENABLE_REAL_MONEY_TRADING cannot be set to true. Aborting boot!"}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: `ValueError: ENABLE_REAL_MONEY_TRADING must be false.`
- **Impact**: Operational exception or system failures.
- **Resolution**: Edit [.env](file:///d:/Stock%20Market/.env) configuration file immediately, resetting values to `false`. Re-verify git ignore boundaries to ensure no local secret leaks.


