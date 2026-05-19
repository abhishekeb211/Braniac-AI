"""Local quality gate runner for StockAI.

This is the single local entrypoint for repeatable process checks. It keeps the
default workflow local-first while still offering a Docker integration gate for
full verification.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable, Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.settings import get_settings, validate_safety_gates
from market_ai.data.training_audit import BLOCKING_STATUSES, TrainingCacheAuditor, summarize_reports
from market_ai.data.training_store import TrainingDataStore
from scripts.audit_training_cache import _resolve_symbols, _resolve_timeframes


CommandRunner = Callable[[list[str]], subprocess.CompletedProcess]


@dataclass
class GateResult:
    name: str
    status: str
    required: bool = True
    duration_seconds: float = 0.0
    command: Optional[list[str]] = None
    reason: str = ""
    details: dict = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return self.status in {"passed", "skipped"} or not self.required

    def as_dict(self) -> dict:
        payload = asdict(self)
        payload["passed"] = self.passed
        return payload


def run_subprocess(command: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        command,
        capture_output=True,
        text=True,
        check=False,
    )


def run_command_gate(
    name: str,
    command: list[str],
    *,
    runner: CommandRunner = run_subprocess,
    required: bool = True,
) -> GateResult:
    start = time.perf_counter()
    result = runner(command)
    duration = time.perf_counter() - start
    output = "\n".join(part for part in [result.stdout, result.stderr] if part).strip()
    return GateResult(
        name=name,
        status="passed" if result.returncode == 0 else "failed",
        required=required,
        duration_seconds=round(duration, 3),
        command=command,
        reason="" if result.returncode == 0 else _trim_output(output),
        details={
            "returncode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
        },
    )


def run_config_safety_gate() -> GateResult:
    start = time.perf_counter()
    try:
        settings = get_settings()
        validate_safety_gates(settings)
        missing_files = [
            path
            for path in ["README.md", ".env.example", "docker-compose.integration.yml", "pytest.ini"]
            if not Path(path).exists()
        ]
        if missing_files:
            return GateResult(
                name="config_safety",
                status="failed",
                duration_seconds=round(time.perf_counter() - start, 3),
                reason=f"Missing required project files: {', '.join(missing_files)}",
                details={"missing_files": missing_files},
            )

        safety = {
            "app_env": settings.app_env,
            "enable_real_money_trading": settings.enable_real_money_trading,
            "enable_auto_order": settings.enable_auto_order,
            "enable_live_trading": settings.enable_live_trading,
            "data_license_mode": settings.data_license_mode,
        }
        if settings.enable_real_money_trading or settings.enable_auto_order:
            return GateResult(
                name="config_safety",
                status="failed",
                duration_seconds=round(time.perf_counter() - start, 3),
                reason="Unsafe trading switches are enabled.",
                details=safety,
            )

        return GateResult(
            name="config_safety",
            status="passed",
            duration_seconds=round(time.perf_counter() - start, 3),
            details=safety,
        )
    except Exception as exc:
        return GateResult(
            name="config_safety",
            status="failed",
            duration_seconds=round(time.perf_counter() - start, 3),
            reason=str(exc),
        )


def run_training_cache_repair_gate(
    *,
    db_path: str,
    symbols: list[str],
    timeframes: list[str],
    apply_fixes: bool,
) -> GateResult:
    start = time.perf_counter()
    if not apply_fixes:
        return GateResult(
            name="training_cache_repair",
            status="skipped",
            required=False,
            duration_seconds=round(time.perf_counter() - start, 3),
            reason="Skipped because --no-fix was supplied.",
        )

    store = TrainingDataStore(db_path=db_path)
    repairs = [
        store.compact_timeframe_buckets(symbol, timeframe)
        for symbol in symbols
        for timeframe in timeframes
    ]
    repaired_count = sum(1 for repair in repairs if repair["repaired"])
    rows_removed = sum(repair["rows_removed"] for repair in repairs)
    return GateResult(
        name="training_cache_repair",
        status="passed",
        required=True,
        duration_seconds=round(time.perf_counter() - start, 3),
        details={
            "database": os.path.abspath(db_path),
            "symbols": symbols,
            "timeframes": timeframes,
            "repaired_slices": repaired_count,
            "rows_removed": rows_removed,
            "repairs": repairs,
        },
    )


def run_training_cache_audit_gate(
    *,
    db_path: str,
    symbols: list[str],
    timeframes: list[str],
    min_rows: int,
    max_gap_ratio: float,
    max_stale_days: Optional[float],
) -> GateResult:
    start = time.perf_counter()
    store = TrainingDataStore(db_path=db_path)
    auditor = TrainingCacheAuditor(
        store,
        min_rows=min_rows,
        max_gap_ratio=max_gap_ratio,
        max_stale_days=max_stale_days,
    )
    reports = auditor.audit_many(symbols, timeframes)
    summary = summarize_reports(reports)
    blocked = [report.as_dict() for report in reports if report.status in BLOCKING_STATUSES]
    status = "failed" if blocked else "passed"
    return GateResult(
        name="training_cache_audit",
        status=status,
        duration_seconds=round(time.perf_counter() - start, 3),
        reason="" if status == "passed" else "Training cache has blocked symbol/timeframe slices.",
        details={
            "database": os.path.abspath(db_path),
            "summary": summary,
            "blocked_reports": blocked,
            "reports": [report.as_dict() for report in reports],
        },
    )


def run_project_health(
    *,
    scope: str,
    apply_fixes: bool,
    training_db_path: str,
    training_symbols: str,
    training_timeframes: str,
    cache_min_rows: int,
    cache_max_gap_ratio: float,
    cache_max_stale_days: Optional[float],
    runner: CommandRunner = run_subprocess,
) -> dict:
    symbols = _resolve_symbols(training_symbols)
    timeframes = _resolve_timeframes(training_timeframes)
    started = time.perf_counter()
    gates: list[GateResult] = [
        run_command_gate("ruff", [sys.executable, "-m", "ruff", "check", "."], runner=runner),
        run_command_gate("unit_tests", [sys.executable, "-m", "pytest", "tests/unit", "-q"], runner=runner),
        run_config_safety_gate(),
        run_training_cache_repair_gate(
            db_path=training_db_path,
            symbols=symbols,
            timeframes=timeframes,
            apply_fixes=apply_fixes,
        ),
        run_training_cache_audit_gate(
            db_path=training_db_path,
            symbols=symbols,
            timeframes=timeframes,
            min_rows=cache_min_rows,
            max_gap_ratio=cache_max_gap_ratio,
            max_stale_days=cache_max_stale_days,
        ),
    ]

    if scope == "full":
        gates.append(
            run_command_gate(
                "docker_integration",
                [
                    "docker",
                    "compose",
                    "-f",
                    "docker-compose.integration.yml",
                    "up",
                    "--build",
                    "--abort-on-container-exit",
                    "--exit-code-from",
                    "integration-tests",
                    "integration-tests",
                ],
                runner=runner,
            )
        )

    overall_status = "passed" if all(gate.passed for gate in gates) else "failed"
    return {
        "status": overall_status,
        "scope": scope,
        "fixes_applied": apply_fixes,
        "duration_seconds": round(time.perf_counter() - started, 3),
        "gates": [gate.as_dict() for gate in gates],
    }


def print_console_report(report: dict) -> None:
    print("=" * 88)
    print(" STOCKAI PROJECT HEALTH")
    print("=" * 88)
    print(f"Status: {report['status'].upper()}  Scope: {report['scope']}  Fixes: {report['fixes_applied']}")
    print("-" * 88)

    headers = ["Gate", "Status", "Required", "Duration", "Reason"]
    rows = [
        [
            gate["name"],
            gate["status"],
            "yes" if gate["required"] else "no",
            f"{gate['duration_seconds']:.3f}s",
            gate["reason"] or "-",
        ]
        for gate in report["gates"]
    ]
    widths = [
        max(len(headers[idx]), *(len(row[idx]) for row in rows)) if rows else len(headers[idx])
        for idx in range(len(headers))
    ]
    print(" | ".join(headers[idx].ljust(widths[idx]) for idx in range(len(headers))))
    print("-+-".join("-" * width for width in widths))
    for row in rows:
        print(" | ".join(row[idx].ljust(widths[idx]) for idx in range(len(headers))))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the local StockAI project health gate.")
    parser.add_argument("--scope", choices=("quick", "full"), default="quick")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON output.")
    parser.add_argument("--no-fix", action="store_true", help="Do not auto-repair safe local cache issues.")
    parser.add_argument("--training-db-path", default="stockai_training.db")
    parser.add_argument("--training-symbols", default="AAPL,MSFT,TCS.NS,RELIANCE.NS,^NSEI")
    parser.add_argument("--training-timeframes", default="1d")
    parser.add_argument("--cache-min-rows", type=int, default=1)
    parser.add_argument("--cache-max-gap-ratio", type=float, default=0.05)
    parser.add_argument("--cache-max-stale-days", type=float, default=None)
    return parser


def _trim_output(output: str, max_chars: int = 1200) -> str:
    if len(output) <= max_chars:
        return output
    return output[:max_chars].rstrip() + "..."


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    report = run_project_health(
        scope=args.scope,
        apply_fixes=not args.no_fix,
        training_db_path=args.training_db_path,
        training_symbols=args.training_symbols,
        training_timeframes=args.training_timeframes,
        cache_min_rows=args.cache_min_rows,
        cache_max_gap_ratio=args.cache_max_gap_ratio,
        cache_max_stale_days=args.cache_max_stale_days,
    )

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print_console_report(report)

    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
