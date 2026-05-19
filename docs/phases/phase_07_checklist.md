# Phase 7 Checklist: Portfolio, Positions, and Live P&L

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## Baseline
- [x] Active source of truth confirmed as `docs/phases/Plan_8_11_17_5_2026.md`.
- [x] Historical repo phase docs use a different numbering system and are not the active execution sequence.
- [x] Existing position endpoints identified under `/api/v1/portfolio`.
- [x] Existing order/trade fills identified under `orders` and `order_trades`.

## Implementation
- [x] Dedicated position ledger service added for average-cost position calculation.
- [x] Partial fills, flat positions, short positions, reversals, realized P&L, unrealized P&L, and day P&L covered by tests.
- [x] Portfolio router integrated with ledger snapshots while preserving existing response contracts.
- [x] Position actions emit operational audit records.
- [x] Live-ready broker adapter boundary added with fail-closed disabled adapter.
- [x] Order placement accepts `paper`, `simulated`, and `live_adapter` execution modes.
- [x] Live adapter attempts require role, explicit confirmation, real-money guardrails, and audit logging.
- [x] Runtime settings changed from absolute hard-block to guarded live-ready configuration.
- [x] System info exposes live adapter boundary and guardrail state.

## Verification
- [x] Targeted Phase 7 tests passed.
- [x] Ruff passed.
- [x] Full unit suite passed.
- [x] Project health quick gate passed.
- [x] Project health full Docker integration gate passed.
- [x] No Sev1/Sev2 blockers remain open.

