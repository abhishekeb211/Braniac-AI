from __future__ import annotations

from datetime import timedelta

from market_ai.pipeline.utils import build_input_hash, is_fresh, utc_now


def test_input_hash_is_stable_for_equivalent_payloads():
    left = {"asset_id": 1, "stage": "prediction", "values": {"b": 2, "a": 1}}
    right = {"values": {"a": 1, "b": 2}, "stage": "prediction", "asset_id": 1}

    assert build_input_hash(left) == build_input_hash(right)


def test_input_hash_changes_when_inputs_change():
    base = {"asset_id": 1, "stage": "signal", "prediction_id": 10}
    changed = {"asset_id": 1, "stage": "signal", "prediction_id": 11}

    assert build_input_hash(base) != build_input_hash(changed)


def test_freshness_window_marks_old_snapshots_stale():
    now = utc_now()

    assert is_fresh(now - timedelta(minutes=10), 30, now=now)
    assert not is_fresh(now - timedelta(minutes=31), 30, now=now)
