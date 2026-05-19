import json
import sqlite3
import subprocess

import pandas as pd

from market_ai.data.training_store import TrainingDataStore
from scripts import project_health


def _successful_runner(command):
    return subprocess.CompletedProcess(command, 0, stdout="ok", stderr="")


def _training_db_with_clean_data(tmp_path):
    db_path = tmp_path / "training.db"
    store = TrainingDataStore(db_path=str(db_path))
    idx = pd.date_range("2026-01-01", periods=3, freq="1D", tz="UTC")
    df = pd.DataFrame(
        {
            "Open": [100.0, 101.0, 102.0],
            "High": [102.0, 103.0, 104.0],
            "Low": [99.0, 100.0, 101.0],
            "Close": [101.0, 102.0, 103.0],
            "Volume": [1000.0, 1100.0, 1200.0],
        },
        index=idx,
    )
    store.save_data("AAPL", "1d", df)
    return str(db_path)


def _insert_raw_rows(db_path, rows):
    conn = sqlite3.connect(db_path)
    conn.executemany(
        """
        INSERT INTO training_ohlcv (symbol, timeframe, timestamp, open, high, low, close, volume)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )
    conn.commit()
    conn.close()


def test_project_health_quick_runs_expected_gates(tmp_path):
    db_path = _training_db_with_clean_data(tmp_path)

    report = project_health.run_project_health(
        scope="quick",
        apply_fixes=True,
        training_db_path=db_path,
        training_symbols="AAPL",
        training_timeframes="1d",
        cache_min_rows=1,
        cache_max_gap_ratio=0.05,
        cache_max_stale_days=None,
        runner=_successful_runner,
    )

    assert report["status"] == "passed"
    assert [gate["name"] for gate in report["gates"]] == [
        "ruff",
        "unit_tests",
        "config_safety",
        "training_cache_repair",
        "training_cache_audit",
    ]
    assert report["gates"][0]["command"] == [
        project_health.sys.executable,
        "-m",
        "ruff",
        "check",
        ".",
    ]


def test_project_health_full_adds_docker_integration_gate(tmp_path):
    db_path = _training_db_with_clean_data(tmp_path)

    report = project_health.run_project_health(
        scope="full",
        apply_fixes=True,
        training_db_path=db_path,
        training_symbols="AAPL",
        training_timeframes="1d",
        cache_min_rows=1,
        cache_max_gap_ratio=0.05,
        cache_max_stale_days=None,
        runner=_successful_runner,
    )

    assert report["status"] == "passed"
    assert report["gates"][-1]["name"] == "docker_integration"
    assert report["gates"][-1]["command"][:4] == [
        "docker",
        "compose",
        "-f",
        "docker-compose.integration.yml",
    ]


def test_project_health_no_fix_skips_repair_and_still_audits(tmp_path):
    db_path = _training_db_with_clean_data(tmp_path)

    report = project_health.run_project_health(
        scope="quick",
        apply_fixes=False,
        training_db_path=db_path,
        training_symbols="AAPL",
        training_timeframes="1d",
        cache_min_rows=1,
        cache_max_gap_ratio=0.05,
        cache_max_stale_days=None,
        runner=_successful_runner,
    )

    repair_gate = next(gate for gate in report["gates"] if gate["name"] == "training_cache_repair")
    audit_gate = next(gate for gate in report["gates"] if gate["name"] == "training_cache_audit")
    assert repair_gate["status"] == "skipped"
    assert repair_gate["required"] is False
    assert audit_gate["status"] == "passed"


def test_project_health_auto_repairs_duplicate_training_cache_buckets(tmp_path):
    db_path = str(tmp_path / "training.db")
    TrainingDataStore(db_path=db_path)
    _insert_raw_rows(
        db_path,
        [
            ("AAPL", "1d", "2026-01-01T09:15:00+00:00", 100.0, 102.0, 99.0, 101.0, 1000.0),
            ("AAPL", "1d", "2026-01-01T15:30:00+00:00", 101.0, 103.0, 100.0, 102.0, 1100.0),
            ("AAPL", "1d", "2026-01-02T09:15:00+00:00", 102.0, 104.0, 101.0, 103.0, 1200.0),
        ],
    )

    report = project_health.run_project_health(
        scope="quick",
        apply_fixes=True,
        training_db_path=db_path,
        training_symbols="AAPL",
        training_timeframes="1d",
        cache_min_rows=1,
        cache_max_gap_ratio=0.05,
        cache_max_stale_days=None,
        runner=_successful_runner,
    )

    repair_gate = next(gate for gate in report["gates"] if gate["name"] == "training_cache_repair")
    audit_gate = next(gate for gate in report["gates"] if gate["name"] == "training_cache_audit")
    assert report["status"] == "passed"
    assert repair_gate["details"]["rows_removed"] == 1
    assert audit_gate["details"]["summary"]["blocked"] == 0


def test_project_health_invalid_training_cache_fails_after_repair(tmp_path):
    db_path = str(tmp_path / "training.db")
    store = TrainingDataStore(db_path=db_path)
    idx = pd.DatetimeIndex([pd.Timestamp("2026-01-01T00:00:00Z")])
    store.save_data(
        "AAPL",
        "1d",
        pd.DataFrame(
            {
                "Open": [100.0],
                "High": [99.0],
                "Low": [98.0],
                "Close": [101.0],
                "Volume": [1000.0],
            },
            index=idx,
        ),
    )

    report = project_health.run_project_health(
        scope="quick",
        apply_fixes=True,
        training_db_path=db_path,
        training_symbols="AAPL",
        training_timeframes="1d",
        cache_min_rows=1,
        cache_max_gap_ratio=0.05,
        cache_max_stale_days=None,
        runner=_successful_runner,
    )

    audit_gate = next(gate for gate in report["gates"] if gate["name"] == "training_cache_audit")
    assert report["status"] == "failed"
    assert audit_gate["status"] == "failed"
    assert audit_gate["details"]["blocked_reports"][0]["invalid_ohlc_rows"] == 1


def test_project_health_json_output_shape(monkeypatch, capsys):
    monkeypatch.setattr(
        project_health,
        "run_project_health",
        lambda **kwargs: {
            "status": "failed",
            "scope": "quick",
            "fixes_applied": True,
            "duration_seconds": 0.1,
            "gates": [
                {
                    "name": "ruff",
                    "status": "failed",
                    "required": True,
                    "duration_seconds": 0.01,
                    "command": ["python", "-m", "ruff", "check", "."],
                    "reason": "ruff failed",
                    "details": {},
                    "passed": False,
                }
            ],
        },
    )

    exit_code = project_health.main(["--scope", "quick", "--json"])
    payload = json.loads(capsys.readouterr().out)

    assert exit_code == 1
    assert payload["gates"][0]["status"] == "failed"
    assert payload["gates"][0]["duration_seconds"] == 0.01
    assert payload["gates"][0]["command"] == ["python", "-m", "ruff", "check", "."]
    assert payload["gates"][0]["reason"] == "ruff failed"
