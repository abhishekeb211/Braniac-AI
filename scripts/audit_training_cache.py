import argparse
import json
import os
from pathlib import Path
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from market_ai.data.assets.symbol_registry import ALL_ASSETS
from market_ai.data.training_audit import BLOCKING_STATUSES, TrainingCacheAuditor, summarize_reports
from market_ai.data.training_store import TrainingDataStore
from market_ai.storage.adapters import DuckDBAdapter


def _resolve_symbols(raw_symbols: str) -> list[str]:
    if raw_symbols.lower() == "all":
        return [asset["yahoo_symbol"] for asset in ALL_ASSETS if "yahoo_symbol" in asset]
    return [symbol.strip() for symbol in raw_symbols.split(",") if symbol.strip()]


def _resolve_timeframes(raw_timeframes: str) -> list[str]:
    return [timeframe.strip() for timeframe in raw_timeframes.split(",") if timeframe.strip()]


def _safe_token(value: str) -> str:
    token = re.sub(r"[^0-9A-Za-z_]+", "_", value)
    return token.strip("_") or "snapshot"


def _snapshot_table_name(symbol: str, timeframe: str) -> str:
    return f"audit_{_safe_token(symbol)}_{_safe_token(timeframe)}"


def _audit_reports(
    store: TrainingDataStore,
    auditor: TrainingCacheAuditor,
    symbols: list[str],
    timeframes: list[str],
    snapshot_backend: str,
    snapshot_dir: str,
) -> list:
    if snapshot_backend == "none":
        return auditor.audit_many(symbols, timeframes)

    reports = []
    base_dir = Path(snapshot_dir)
    base_dir.mkdir(parents=True, exist_ok=True)
    for symbol in symbols:
        for timeframe in timeframes:
            frame = store.load_cached_data(symbol, timeframe)
            if snapshot_backend == "parquet":
                snapshot_path = base_dir / f"{_safe_token(symbol)}_{_safe_token(timeframe)}.parquet"
                store.export_parquet_snapshot(frame, snapshot_path)
                reports.append(auditor.audit_parquet_snapshot(symbol, timeframe, str(snapshot_path)))
            elif snapshot_backend == "duckdb":
                table_name = _snapshot_table_name(symbol, timeframe)
                store.export_duckdb_snapshot(table_name, frame)
                reports.append(auditor.audit_duckdb_snapshot(symbol, timeframe, table_name))
            else:
                raise ValueError(f"Unsupported snapshot backend: {snapshot_backend}")
    return reports


def _format_table(reports) -> str:
    headers = ["Symbol", "TF", "Status", "Ready", "Rows", "Start", "End", "Gaps", "Reasons"]
    rows = []
    for report in reports:
        rows.append(
            [
                report.symbol,
                report.timeframe,
                report.status,
                "yes" if report.ready_for_training else "no",
                str(report.rows),
                report.start or "-",
                report.end or "-",
                str(report.gap_count),
                "; ".join(report.reasons) if report.reasons else "-",
            ]
        )

    widths = [
        max(len(headers[idx]), *(len(row[idx]) for row in rows)) if rows else len(headers[idx])
        for idx in range(len(headers))
    ]
    lines = [
        " | ".join(headers[idx].ljust(widths[idx]) for idx in range(len(headers))),
        "-+-".join("-" * width for width in widths),
    ]
    lines.extend(
        " | ".join(row[idx].ljust(widths[idx]) for idx in range(len(headers)))
        for row in rows
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit the local StockAI offline training cache.")
    parser.add_argument(
        "--db-path",
        default="stockai_training.db",
        help="Path to the SQLite training cache database.",
    )
    parser.add_argument(
        "--symbols",
        default="AAPL,MSFT,TCS.NS,RELIANCE.NS,^NSEI",
        help="Comma-separated Yahoo symbols or 'all' for registered Yahoo-backed assets.",
    )
    parser.add_argument(
        "--timeframes",
        default="1d",
        help="Comma-separated timeframes to audit, e.g. 5m,15m,1h,4h,1d.",
    )
    parser.add_argument("--min-rows", type=int, default=50, help="Minimum rows required per symbol/timeframe.")
    parser.add_argument(
        "--max-gap-ratio",
        type=float,
        default=0.05,
        help="Maximum tolerated gap ratio before status becomes warning.",
    )
    parser.add_argument(
        "--max-stale-days",
        type=float,
        default=None,
        help="Maximum age in days of the newest candle before status becomes stale.",
    )
    parser.add_argument(
        "--format",
        choices=("table", "json"),
        default="table",
        help="Output format.",
    )
    parser.add_argument(
        "--fail-on-blocked",
        action="store_true",
        help="Exit with status 1 when any audit result is failed, incomplete, or stale.",
    )
    parser.add_argument(
        "--snapshot-backend",
        choices=("none", "parquet", "duckdb"),
        default="none",
        help="Optional storage-backed audit path for maintenance validation.",
    )
    parser.add_argument(
        "--snapshot-dir",
        default="scratch/training_snapshots",
        help="Directory for parquet snapshots when --snapshot-backend=parquet.",
    )
    parser.add_argument(
        "--snapshot-duckdb-path",
        default=":memory:",
        help="DuckDB database path when --snapshot-backend=duckdb.",
    )
    args = parser.parse_args()

    symbols = _resolve_symbols(args.symbols)
    timeframes = _resolve_timeframes(args.timeframes)
    store = TrainingDataStore(
        db_path=args.db_path,
        duckdb_adapter=DuckDBAdapter(args.snapshot_duckdb_path),
    )
    auditor = TrainingCacheAuditor(
        store,
        min_rows=args.min_rows,
        max_gap_ratio=args.max_gap_ratio,
        max_stale_days=args.max_stale_days,
    )

    reports = _audit_reports(
        store,
        auditor,
        symbols,
        timeframes,
        snapshot_backend=args.snapshot_backend,
        snapshot_dir=args.snapshot_dir,
    )
    summary = summarize_reports(reports)

    if args.format == "json":
        print(json.dumps({"summary": summary, "reports": [report.as_dict() for report in reports]}, indent=2))
    else:
        print("=" * 72)
        print(" STOCKAI OFFLINE TRAINING CACHE AUDIT")
        print("=" * 72)
        print(f"Database: {os.path.abspath(args.db_path)}")
        print(f"Snapshot Backend: {args.snapshot_backend}")
        print(f"Summary:  {summary}")
        print("-" * 72)
        print(_format_table(reports))

    if args.fail_on_blocked and any(report.status in BLOCKING_STATUSES for report in reports):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
