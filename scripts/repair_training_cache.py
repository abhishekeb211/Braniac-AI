import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from market_ai.data.assets.symbol_registry import ALL_ASSETS
from market_ai.data.training_audit import TrainingCacheAuditor, summarize_reports
from market_ai.data.training_store import TrainingDataStore


def _resolve_symbols(raw_symbols: str) -> list[str]:
    if raw_symbols.lower() == "all":
        return [asset["yahoo_symbol"] for asset in ALL_ASSETS if "yahoo_symbol" in asset]
    return [symbol.strip() for symbol in raw_symbols.split(",") if symbol.strip()]


def _resolve_timeframes(raw_timeframes: str) -> list[str]:
    return [timeframe.strip() for timeframe in raw_timeframes.split(",") if timeframe.strip()]


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Canonicalize and compact duplicate buckets in the StockAI training cache."
    )
    parser.add_argument("--db-path", default="stockai_training.db", help="Path to the SQLite training cache.")
    parser.add_argument(
        "--symbols",
        default="AAPL,MSFT,TCS.NS,RELIANCE.NS,^NSEI",
        help="Comma-separated Yahoo symbols or 'all' for registered Yahoo-backed assets.",
    )
    parser.add_argument(
        "--timeframes",
        default="1d",
        help="Comma-separated timeframes to repair.",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply repairs. Without this flag, the command only reports planned repairs.",
    )
    parser.add_argument(
        "--format",
        choices=("table", "json"),
        default="table",
        help="Output format.",
    )
    args = parser.parse_args()

    symbols = _resolve_symbols(args.symbols)
    timeframes = _resolve_timeframes(args.timeframes)
    store = TrainingDataStore(db_path=args.db_path)
    auditor = TrainingCacheAuditor(store, min_rows=1)

    before_reports = auditor.audit_many(symbols, timeframes)
    before_summary = summarize_reports(before_reports)

    repairs = []
    if args.apply:
        for symbol in symbols:
            for timeframe in timeframes:
                repairs.append(store.compact_timeframe_buckets(symbol, timeframe))

    after_reports = auditor.audit_many(symbols, timeframes) if args.apply else before_reports
    after_summary = summarize_reports(after_reports)

    payload = {
        "database": os.path.abspath(args.db_path),
        "mode": "apply" if args.apply else "dry_run",
        "before": before_summary,
        "after": after_summary,
        "repairs": repairs,
        "blocked_before": [
            report.as_dict()
            for report in before_reports
            if report.duplicate_timeframe_bucket_rows or report.duplicate_timestamp_rows
        ],
    }

    if args.format == "json":
        print(json.dumps(payload, indent=2))
        return 0

    print("=" * 76)
    print(" STOCKAI TRAINING CACHE REPAIR")
    print("=" * 76)
    print(f"Database: {payload['database']}")
    print(f"Mode:     {payload['mode']}")
    print(f"Before:   {before_summary}")
    print(f"After:    {after_summary}")
    print("-" * 76)

    if args.apply:
        for repair in repairs:
            print(
                f"{repair['symbol']} {repair['timeframe']}: "
                f"{repair['rows_before']} -> {repair['rows_after']} rows, "
                f"removed={repair['rows_removed']}, "
                f"canonicalized={repair['canonicalized_rows']}, "
                f"duplicate_buckets={repair['duplicate_bucket_rows']}"
            )
    else:
        print("Dry run only. Re-run with --apply to compact duplicate timeframe buckets.")
        for report in payload["blocked_before"]:
            print(
                f"{report['symbol']} {report['timeframe']}: "
                f"duplicate_timestamps={report['duplicate_timestamp_rows']}, "
                f"duplicate_buckets={report['duplicate_timeframe_bucket_rows']}"
            )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
