# Phase 06 Release Notes - Advanced Order Features

Date: 2026-05-17
Status: done

## Scope Delivered

- Added auditable advanced-order workflow tables:
  - advanced_order_workflows
  - advanced_order_legs
- Added Alembic revision for advanced workflow persistence:
  - alembic/versions/016_advanced_order_workflows.py
- Added advanced-order APIs for:
  - basket create/execute/clone/reorder
  - conditional order create and trigger evaluation
  - bracket workflow create with risk-reward preview
  - order slicing with partial-failure reporting
  - one-click settings and quick actions
- Wired advanced orders router under:
  - /api/v1/advanced-orders

## Verification Summary

- Targeted lint: passed.
- Targeted Phase 6 unit tests: passed.
- Full project gate: passed.
- Latest commands:
  - ruff check services/api/routers/advanced_orders.py tests/unit/test_phase_06_advanced_orders.py
  - pytest -q tests/unit/test_phase_06_advanced_orders.py
  - python scripts/project_health.py --scope full

## Known Non-Blocking Warnings

- RequestsDependencyWarning in the local Python environment (urllib3/chardet/charset_normalizer mismatch warning).

## Forward Link

- Phase 7 baseline starts next: portfolio, positions, and live P&L.
