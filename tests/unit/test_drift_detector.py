"""
Unit tests for DriftDetector in market_ai/monitoring/drift.py.

All tests are pure-Python — no DB, no async required.
Only compute_psi() and compute_kl() are tested here;
check_asset() requires a live DB and is covered in integration tests.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from market_ai.monitoring.drift import DriftDetector


@pytest.fixture
def detector() -> DriftDetector:
    return DriftDetector()


class TestPSI:
    def test_identical_distributions_psi_near_zero(self, detector: DriftDetector):
        rng = np.random.default_rng(42)
        data = pd.Series(rng.normal(0, 1, 500))
        psi = detector.compute_psi(data, data)
        assert psi < 0.01, f"PSI for identical distributions should be ~0, got {psi}"

    def test_highly_shifted_distribution_psi_above_alert_threshold(
        self, detector: DriftDetector
    ):
        rng = np.random.default_rng(0)
        baseline = pd.Series(rng.normal(0, 1, 500))
        shifted  = pd.Series(rng.normal(5, 1, 500))   # shifted by 5 std devs
        psi = detector.compute_psi(baseline, shifted)
        assert psi > 0.20, f"PSI for strongly shifted data should be > 0.20, got {psi}"

    def test_stable_distribution_psi_below_warning_threshold(
        self, detector: DriftDetector
    ):
        rng = np.random.default_rng(7)
        baseline = pd.Series(rng.normal(0, 1, 500))
        current  = pd.Series(rng.normal(0, 1, 500))   # same distribution, different draw
        psi = detector.compute_psi(baseline, current)
        assert psi < 0.10, f"PSI for stable data should be < 0.10, got {psi}"

    def test_psi_returns_float(self, detector: DriftDetector):
        data = pd.Series(range(100), dtype=float)
        psi = detector.compute_psi(data, data)
        assert isinstance(psi, float)


class TestKLDivergence:
    def test_identical_distributions_kl_near_zero(self, detector: DriftDetector):
        rng = np.random.default_rng(3)
        data = pd.Series(rng.normal(0, 1, 500))
        kl = detector.compute_kl(data, data)
        assert kl < 0.05, f"KL for identical distributions should be ~0, got {kl}"

    def test_shifted_distribution_kl_positive(self, detector: DriftDetector):
        rng = np.random.default_rng(5)
        baseline = pd.Series(rng.normal(0, 1, 500))
        shifted  = pd.Series(rng.normal(3, 1, 500))
        kl = detector.compute_kl(baseline, shifted)
        assert kl > 0.0, "KL divergence for shifted distribution must be positive"

    def test_kl_returns_finite_float(self, detector: DriftDetector):
        rng = np.random.default_rng(9)
        a = pd.Series(rng.uniform(0, 1, 300))
        b = pd.Series(rng.uniform(0, 1, 300))
        kl = detector.compute_kl(a, b)
        assert isinstance(kl, float)
        assert math.isfinite(kl)
