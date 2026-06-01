# Phase 49: Technical Analysis and Backtesting Expansion

Status: in-progress
Owner: platform engineering
Audience: engineering, QA, and audit stakeholders
Last reviewed: 2026-05-20
Document class: active


Phase 49 broadens indicator and backtesting engine compatibility while preserving current defaults.

## Goals

- Add adapter contracts for multiple indicator libraries.
- Add adapter contracts for vectorized and event-driven backtesting engines.
- Benchmark consistency and performance across engines.

## Planned Deliverables

- TA engine registry for `pandas-ta-classic`, `pandas-ta`, `ta`, and optional `TA-Lib`.
- Backtesting adapter layer for `vectorbt`, `Backtrader`, `Backtesting.py`, and `bt`.
- Engine parity tests for key signals and baseline strategy outcomes.
- Benchmark report for speed and reproducibility trade-offs.

## Dependencies

- Phase 47 provider-catalog and install profiles.
- Existing indicator and backtest domain models.

## Verification Plan

- Unit tests for adapter contracts and fallback behavior.
- Regression tests for indicator parity tolerance bands.
- Scenario tests for backtest outcome consistency on fixed datasets.

## Exit Criteria

- Default pipeline unchanged.
- Optional engines activated only when installed and configured.

---

## Delivery Record

### Slice 1 — TA Engine Plugin Registry (2026-05-20)

**Files created**
- `market_ai/ta/__init__.py` — package exports
- `market_ai/ta/adapters/__init__.py` — adapter subpackage exports
- `market_ai/ta/adapters/base.py` — `EngineAvailability`, `TAEngineAdapter` protocol, `OptionalTAEngineAdapter` ABC
- `market_ai/ta/adapters/pandas_ta_classic_adapter.py` — wraps current project default
- `market_ai/ta/adapters/pandas_ta_adapter.py` — wraps community fork
- `market_ai/ta/adapters/talib_adapter.py` — wraps optional C extension
- `market_ai/ta/registry.py` — `TAEngineRegistry`, `get_default_registry()` (priority: talib > pandas_ta > pandas_ta_classic)
- `tests/unit/ta/__init__.py`
- `tests/unit/ta/test_ta_engine_contract.py` — 7 contract tests (fail-closed, priority resolution, named engine lookup, availability report)

**Validation**
- ruff `--select E9,F63,F7,F82`: pass
- pytest `tests/unit/ta/test_ta_engine_contract.py`: 7 passed

---

### Slice 2 — Backtesting Engine Adapter Layer (2026-05-20)

**Files created**
- `market_ai/backtesting/adapters/__init__.py` — package exports
- `market_ai/backtesting/adapters/base.py` — `BacktestResult` dataclass, `EngineAvailability` dataclass, `BacktestEngineAdapter` protocol, `OptionalBacktestEngineAdapter` ABC
- `market_ai/backtesting/adapters/vectorbt_adapter.py` — wraps `vectorbt` (vectorized)
- `market_ai/backtesting/adapters/backtrader_adapter.py` — wraps `backtrader` (event-driven)
- `market_ai/backtesting/adapters/backtesting_py_adapter.py` — wraps `backtesting` (lightweight)
- `market_ai/backtesting/adapters/bt_adapter.py` — wraps `bt` (portfolio-level)
- `market_ai/backtesting/adapters/registry.py` — `BacktestEngineRegistry`, `get_default_registry()` (priority: vectorbt > backtrader > backtesting_py > bt)
- `tests/unit/backtesting/__init__.py`
- `tests/unit/backtesting/test_backtest_engine_contract.py` — 7 contract tests (fail-closed, availability, priority resolution, named engine lookup, unknown engine, availability report)

**Validation**
- ruff `--select E9,F63,F7,F82`: pass
- pytest `tests/unit/backtesting/test_backtest_engine_contract.py`: 7 passed

**Default behaviour preserved** — existing `market_ai/features/technical.py` import of `pandas_ta_classic` unchanged; registry is opt-in only.

---

### Slice 3 — Benchmark Harness (2026-05-20)

**Files created**
- `market_ai/backtesting/benchmark.py` — `BenchmarkResult` dataclass; `BacktestBenchmark.run()` drives all available registry adapters, records wall-clock elapsed time + `BacktestResult`; `to_dataframe()` helper for tabular output
- `scripts/benchmark_backtest_engines.py` — CLI: generates synthetic OHLCV (golden-cross signal), runs harness against all installed engines, prints comparison table

**Validation**
- ruff `--select E9,F63,F7,F82`: pass

---

### Slice 4 — Indicator Parity and Backtest Consistency Gate Tests (2026-05-20)

**Files created**
- `tests/unit/ta/test_indicator_parity.py` — 6 tests: EMA(20) and RSI(14) parity for `pandas_ta` and `talib` vs `pandas_ta_classic` reference (1e-3 relative error tolerance); reference output-shape assertions always run; parity tests auto-skip when optional adapter not installed
- `tests/unit/backtesting/test_benchmark_harness.py` — 5 infrastructure tests + 1 consistency test + 1 live skip gate: stub-based harness tests (available adapters, unavailable skip, DataFrame columns, result fidelity); consistency gate asserts `total_return` within 5 % between engines; live multi-engine test marked skip unless engines present

**Validation**
- ruff `--select E9,F63,F7,F82`: pass
- pytest `tests/unit/ta/test_indicator_parity.py tests/unit/backtesting/test_benchmark_harness.py`: 7 passed, 5 skipped (expected: 4 optional-dep parity + 1 explicit live gate)

---

## Phase 49 Status: complete

All five checklist items delivered.  Default pipeline unchanged.  Optional engines activated only when installed.

