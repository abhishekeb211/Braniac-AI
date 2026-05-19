import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from market_ai.data.assets.symbol_registry import ALL_ASSETS
from market_ai.data.training_audit import BLOCKING_STATUSES, TrainingCacheAuditor, summarize_reports
from market_ai.data.training_store import TrainingDataStore


def _resolve_symbols(raw_symbols: str) -> list[str]:
    if raw_symbols.lower() == "all":
        return [asset["yahoo_symbol"] for asset in ALL_ASSETS if "yahoo_symbol" in asset]
    return [symbol.strip() for symbol in raw_symbols.split(",") if symbol.strip()]


def _resolve_timeframes(raw_timeframes: str) -> list[str]:
    return [timeframe.strip() for timeframe in raw_timeframes.split(",") if timeframe.strip()]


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
    args = parser.parse_args()

    symbols = _resolve_symbols(args.symbols)
    timeframes = _resolve_timeframes(args.timeframes)
    store = TrainingDataStore(db_path=args.db_path)
    auditor = TrainingCacheAuditor(
        store,
        min_rows=args.min_rows,
        max_gap_ratio=args.max_gap_ratio,
        max_stale_days=args.max_stale_days,
    )

    reports = auditor.audit_many(symbols, timeframes)
    summary = summarize_reports(reports)

    if args.format == "json":
        print(json.dumps({"summary": summary, "reports": [report.as_dict() for report in reports]}, indent=2))
    else:
        print("=" * 72)
        print(" STOCKAI OFFLINE TRAINING CACHE AUDIT")
        print("=" * 72)
        print(f"Database: {os.path.abspath(args.db_path)}")
        print(f"Summary:  {summary}")
        print("-" * 72)
        print(_format_table(reports))

    if args.fail_on_blocked and any(report.status in BLOCKING_STATUSES for report in reports):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
