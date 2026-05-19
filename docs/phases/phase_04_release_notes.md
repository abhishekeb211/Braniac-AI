# Phase 04 Release Notes - Charting System

Date: 2026-05-17
Status: done

## Scope Delivered

- Added a dedicated chart workspace API for:
  - historical OHLCV chart data
  - chart type selection
  - timeframe selection
  - technical indicator payloads
  - persisted chart annotations
- Reused the existing asset OHLCV store for chart loading.
- Reused user preferences for saved chart layouts and theme defaults.
- Reused chart annotations for persisted drawing tools.

## Verification Summary

- Targeted lint: passed.
- Targeted Phase 4 unit tests: passed.
- Full project gate: passed.
- Latest commands:
  - pytest -q tests/unit/test_phase_04_charting.py
  - python scripts/project_health.py --scope full

## Known Non-Blocking Warnings

- RequestsDependencyWarning in the local Python environment (urllib3/chardet/charset_normalizer mismatch warning).
- pandas_ta_classic emits a deprecation warning for pkg_resources during chart indicator calculation.
- pandas_ta_classic emits a timezone-to-period warning during VWAP calculation.

## Forward Link

- Phase 5 baseline starts next: order management system.
