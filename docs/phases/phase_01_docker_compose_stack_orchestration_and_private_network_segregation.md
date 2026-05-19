# Phase 01: Docker-Compose Stack Orchestration & Private Network Segregation

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## 1. Requirements & Objectives
This document establishes the granular technical blueprint, functional requirements, and verification guidelines for **Phase 01** of the StockAI Platform.

### Core Goals
- Implement: Establish a secure, dual-network container topology to isolate internal datastores from public-facing gateways.
- Satisfy the following specific requirements:
- Setup custom bridges: `private-network` (subnet 172.20.0.0/16) and `public-network` (subnet 172.21.0.0/16).
- Isolate TimescaleDB, Redis, MinIO, MLflow, and Flower on `private-network`.
- Bind public ports for FastAPI (8000) and Frontend (3005) only; keep databases bound to localhost (127.0.0.1) or internal aliases.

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

### Function 1: `Docker-Compose Core Configuration Specification`
- **Parameters**: No direct Python signature; defined in YAML compose file.
- **Return Type**: Multi-container Docker network namespace.
- **Purpose & Logic**: Orchestrates all 11 services across insulated bridge interfaces.



---

## 4. Verification & Testing Plan
To guarantee robustness and exclude implementation gaps, verification utilizes two distinct execution scopes:

### Automated Unit Assertions
- Create and execute corresponding test files:
  - Test Target File: [tests/unit/test_phase_01.py](file:///d:/Stock%20Market/tests/unit/test_phase_01.py)
  - Assert the following conditions:
  - Validate bridge mapping by executing `docker network inspect public-network`.
- Verify internal service isolation: attempt pinging `postgres` container from a generic host outside the network. It must be unreachable.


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
`{"level": "INFO", "msg": "Docker bridge private-network established successfully. Subnet assigned: 172.20.0.0/16"}`
```

### Failure & Exception Error Logs
- Exception log output format:
```json
`{"level": "FATAL", "msg": "Port binding collision on host port 5432. Address already in use."}`
```

---

## 6. Troubleshooting & Issue Solving
The following guide documents common error scenarios, exceptions, and specific resolution steps:

### Scenario: Port 5432 or 6379 already occupied on the host.
- **Impact**: Operational exception or system failures.
- **Resolution**: Edit host port bindings in [docker-compose.yml](file:///d:/Stock%20Market/docker-compose.yml) to redirect conflicting ports or stop local services using standard shell utilities (e.g. `Stop-Service postgresql`).

### Scenario: Networks failing to handshake across subnets.
- **Impact**: Operational exception or system failures.
- **Resolution**: Define external/internal flags properly in network descriptors and verify driver defaults to bridge.


