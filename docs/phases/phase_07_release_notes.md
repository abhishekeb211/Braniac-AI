# Phase 7 Release Notes: Portfolio, Positions, and Live P&L

Status: historical record
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-19
Document class: historical


## Delivered
- Added a dedicated position ledger service for average-cost position snapshots derived from executed fills.
- Preserved existing portfolio API contracts while improving P&L correctness for partial fills, flat positions, shorts, and reversals.
- Added audit records for position actions: exit, reverse, add, reduce, stop-loss, target, and product conversion.
- Added a live-ready broker adapter boundary that fails closed until a concrete broker adapter is implemented.
- Added guarded live trading settings so real-money mode can only boot when all required guardrails are explicit.
- Exposed live adapter guardrail state through `/api/v1/system/info`.

## Verification
- `python -m pytest tests/unit/test_phase_02.py tests/unit/test_phase_05_orders.py tests/unit/test_phase_07_positions.py tests/unit/test_phase_07_position_ledger.py -q` passed.
- `ruff check config market_ai services tests/unit/test_phase_02.py tests/unit/test_phase_05_orders.py tests/unit/test_phase_07_positions.py tests/unit/test_phase_07_position_ledger.py` passed.
- `python scripts/project_health.py --scope quick --json` passed.
- `python scripts/project_health.py --scope full --json` passed, including Docker integration.

## Notes
- The live path is adapter-ready only. No Zerodha, Angel, or other broker submission is active in Phase 7.
- Historical StockAI numbered phase docs remain in the repo, but the active execution source is `docs/phases/Plan_8_11_17_5_2026.md`.

