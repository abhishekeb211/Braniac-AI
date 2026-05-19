# Phase 47 Checklist - Multi-Source Collection Expansion

Status: done

## Acceptance Map

- [x] 40+ tool provider catalog exists and is phase mapped.
- [x] Capability matrix helpers implemented (package, credentials, enabled flags).
- [x] Provider capabilities API endpoints added.
- [x] Provider capability tests added and passing.
- [x] Source router fallback chain extended with capability-aware provider gating for yfinance/alpha_vantage/ccxt.
- [x] Provider-specific source clients added for Finnhub/Polygon/TwelveData/EODHD/Tiingo.
- [x] Admin capability endpoint integrated with auth/roles in production mode.
- [x] Phase 47 full gate artifact captured.

## Verification Evidence

- Targeted lint:
  - `ruff check market_ai/data/sources/source_router.py market_ai/data/sources/polygon_client.py market_ai/data/sources/tiingo_client.py market_ai/data/sources/eodhd_client.py market_ai/data/sources/rate_limit_manager.py tests/unit/test_source_router_contract.py`
  - `ruff check market_ai/data/sources/provider_catalog.py market_ai/data/sources/__init__.py services/api/routers/providers.py tests/unit/test_phase_47_provider_catalog.py`
- Targeted tests:
  - `python -m pytest -q tests/unit/test_phase_47_provider_catalog.py`
  - `python -m pytest -q tests/unit/test_source_router_contract.py tests/unit/test_phase_47_provider_catalog.py`
- Full gate artifact:
  - `python scripts/phase_47_full_gate.py`
  - `docs/phases/artifacts/phase_47_full_gate_20260519_044743.md`

## Notes

- Implementation is additive and fail-closed for credential-required providers.
- Existing default sources remain unchanged.
- Source-router and provider-catalog contract suites currently pass with expanded provider fallbacks and admin capability management (20 passed).
- Full gate run is now fully passing, including docker and project-health checks.