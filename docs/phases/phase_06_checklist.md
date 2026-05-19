# Phase 06 Checklist - Advanced Order Features

Status: done

## Acceptance Map

- [x] Baseline inventory mapped against specification and current code paths
- [x] Basket order workflow implemented with leg-level persistence
- [x] Conditional order workflow implemented with trigger evaluation
- [x] Bracket-style entry/stop-loss/target flow implemented
- [x] Order slicing implemented with partial-failure handling
- [x] One-click trading settings and quick actions implemented with safety controls
- [x] Phase 6 unit regression coverage added
- [x] Phase 6 full gate green after implementation

## Verification Evidence

- Spec source: [docs/FULL_TRADING_PLATFORM_SPECIFICATION.md](docs/FULL_TRADING_PLATFORM_SPECIFICATION.md)
- Advanced orders API: [services/api/routers/advanced_orders.py](services/api/routers/advanced_orders.py)
- Advanced workflow schema: [market_ai/db/models.py](market_ai/db/models.py)
- Advanced workflow migration: [alembic/versions/016_advanced_order_workflows.py](alembic/versions/016_advanced_order_workflows.py)
- Advanced-order tests: [tests/unit/test_phase_06_advanced_orders.py](tests/unit/test_phase_06_advanced_orders.py)

## Baseline Notes

- Phase 5 is complete and signed off.
- Phase 6 is implemented as an orchestration layer on top of OMS primitives.
- Advanced workflows are auditable through persistent workflow and leg records.

## Open Items

- [x] Map schema additions needed for advanced-order auditability.
- [x] Identify the smallest API surface for baskets/conditional/bracket/slicing/one-click.
- [x] Identify regression tests for advanced-order behavior.
