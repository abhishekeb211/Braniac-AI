# Phase 01 Full Gate Runbook

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


Date: 2026-05-17
Purpose: deterministic rerun record for Phase 01 sign-off.

## Preconditions

- Docker Desktop daemon is running.
- Integration compose network is available.
- PostgreSQL host "postgres" is reachable from migration execution context.

## Recommended One-Command Path

- python scripts/phase_01_full_gate.py

This command runs the full gate sequence and attempts to classify each step as:
- passed
- blocked_environment
- failed

## Equivalent Manual Sequence

1. python -m pytest tests/integration -q
2. python -m pytest tests/integration/test_e2e_trading_flow.py -q
3. python -m pytest tests/integration_live/test_full_stack_pipeline.py -q
4. python -m alembic upgrade head
5. python scripts/project_health.py --scope full

## Current Last Known Results

- Step 1 passed.
- Step 2 passed.
- Step 3 passed.
- Step 4 passed.
- Step 5 passed.

## Sign-Off Completion Rule

After rerun, phase status remains done only when:
- full gate is green,
- no Sev1/Sev2 blocker remains,
- sign-off notes include command outputs.
