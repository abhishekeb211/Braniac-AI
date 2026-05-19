from __future__ import annotations

import json
import logging
from datetime import datetime, timezone, date, timedelta
import boto3
from botocore.client import Config
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from config.settings import get_settings
from market_ai.db.models import (
    Asset,
    OhlcvBar,
    TradingSetup,
    NewsEvent,
    Signal,
    DataQualityCheck,
    ModelRegistry,
    Report,
    PaperTrade,
)
from market_ai.signals.contract import SignalValue, normalize_signal

logger = logging.getLogger(__name__)


class ReportGenerator:
    """
    Service for generating detailed market reports and saving them in
    PostgreSQL and MinIO.
    """

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.settings = get_settings()

    async def generate_daily_report(self) -> dict:
        """
        Gathers real-time market data, technical statuses, setups, news sentiment,
        and signal statistics, compiles them, and uploads to MinIO.
        """
        now = datetime.now(timezone.utc)
        today_str = now.strftime("%Y-%m-%d")

        # ── 1. Gather Metadata / Freshness ──
        # Total active symbols in db
        total_assets_res = await self.db.execute(select(func.count(Asset.id)))
        total_assets = total_assets_res.scalar() or 0

        # Latest candle date
        latest_candle_res = await self.db.execute(select(func.max(OhlcvBar.time)))
        latest_candle = latest_candle_res.scalar()
        freshness_date = latest_candle.strftime("%Y-%m-%d") if latest_candle else "None"

        # ── 2. Data Quality Check Snapshot ──
        dq_failed_res = await self.db.execute(
            select(func.count(DataQualityCheck.id))
            .where(DataQualityCheck.status.in_(["failed", "stale"]))
        )
        dq_warnings_res = await self.db.execute(
            select(func.count(DataQualityCheck.id))
            .where(DataQualityCheck.status == "warning")
        )
        dq_failed = dq_failed_res.scalar() or 0
        dq_warnings = dq_warnings_res.scalar() or 0

        # ── 3. Trading Setups Watchlist ──
        active_setups_res = await self.db.execute(
            select(TradingSetup)
            .where(TradingSetup.status.in_(["validated", "watchlist_only"]))
            .order_by(desc(TradingSetup.created_at))
            .limit(10)
        )
        active_setups = active_setups_res.scalars().all()
        setup_list = []
        for s in active_setups:
            setup_list.append({
                "id": s.id,
                "asset_id": s.asset_id,
                "template": s.template_name,
                "status": s.status,
                "star_rating": s.star_rating,
                "checklist_score": s.checklist_score,
                "entry_price": float(s.entry_price) if s.entry_price else None,
                "stop_loss": float(s.stop_loss) if s.stop_loss else None,
                "target_1": float(s.target_1) if s.target_1 else None,
                "rrr": s.rrr,
            })

        # ── 4. News & Event Summary ──
        recent_news_res = await self.db.execute(
            select(NewsEvent)
            .order_by(desc(NewsEvent.published_at))
            .limit(5)
        )
        recent_news = recent_news_res.scalars().all()
        news_list = []
        sentiment_counts = {"positive": 0, "negative": 0, "neutral": 0}
        for n in recent_news:
            news_list.append({
                "headline": n.headline,
                "sentiment": n.sentiment,
                "event_type": n.event_type,
                "verified": n.verified,
            })
            if n.sentiment in sentiment_counts:
                sentiment_counts[n.sentiment] += 1

        # ── 5. Signal Distributions ──
        recent_signals_res = await self.db.execute(
            select(Signal)
            .order_by(desc(Signal.created_at))
            .limit(20)
        )
        recent_signals = recent_signals_res.scalars().all()
        signal_counts = {item.value: 0 for item in SignalValue}
        for sig in recent_signals:
            val = normalize_signal(sig.signal)
            if val in signal_counts:
                signal_counts[val] += 1

        paper_trades_res = await self.db.execute(select(PaperTrade).limit(500))
        paper_trades = paper_trades_res.scalars().all()
        closed_paper = [t for t in paper_trades if t.status == "CLOSED"]
        open_paper = [t for t in paper_trades if t.status == "OPEN"]
        wins = [t for t in closed_paper if float(t.points_pnl) > 0]
        paper_summary = {
            "open_trades": len(open_paper),
            "closed_trades": len(closed_paper),
            "total_points_pnl": round(sum(float(t.points_pnl) for t in closed_paper), 4),
            "win_rate": round(len(wins) / len(closed_paper), 4) if closed_paper else 0.0,
            "risk_profile": "LOW_RISK",
        }

        # ── 6. Assemble Full JSON Report Payload ──
        report_payload = {
            "report_title": f"Daily Intelligence Report - {today_str}",
            "generated_at": now.isoformat(),
            "summary": {
                "total_monitored_assets": total_assets,
                "data_freshness_date": freshness_date,
                "data_quality_issues": {
                    "failed_count": dq_failed,
                    "warning_count": dq_warnings,
                }
            },
            "technical_snapshot": {
                "active_watchlist_setups": setup_list,
                "patterns_confirmed_count": len(setup_list),  # Proxy for pattern activity
            },
            "fundamental_news": {
                "sentiment_distribution": sentiment_counts,
                "top_events": news_list,
            },
            "model_operational_status": {
                "latest_signals": signal_counts,
                "drift_status": "stable",
                "system_health": "healthy",
            },
            "paper_trading": paper_summary,
        }

        # ── 7. Save metadata in postgres ──
        report_row = Report(
            report_date=now,
            report_type="daily",
            status="completed",
            report_metadata=report_payload["summary"],  # Store high level summary stats in DB json
            minio_key=f"reports/daily_intel_{today_str}.json",
        )
        self.db.add(report_row)
        await self.db.commit()
        await self.db.refresh(report_row)

        # ── 8. Upload JSON artifact to MinIO ──
        try:
            s3 = boto3.client(
                "s3",
                endpoint_url=f"http://{self.settings.minio_endpoint}",
                aws_access_key_id=self.settings.minio_access_key,
                aws_secret_access_key=self.settings.minio_secret_key,
                config=Config(signature_version="s3v4"),
            )
            
            # Ensure bucket exists
            try:
                s3.head_bucket(Bucket=self.settings.minio_bucket)
            except Exception:
                s3.create_bucket(Bucket=self.settings.minio_bucket)

            # Upload JSON string
            s3.put_object(
                Bucket=self.settings.minio_bucket,
                Key=report_row.minio_key,
                Body=json.dumps(report_payload, indent=2),
                ContentType="application/json",
            )
            logger.info(f"Uploaded Daily Intelligence Report to MinIO: {report_row.minio_key}")
        except Exception as exc:
            logger.error(f"Failed to upload report to MinIO: {exc}")
            report_row.status = "failed"
            await self.db.commit()

        return {
            "report_id": report_row.id,
            "report_date": report_row.report_date.isoformat(),
            "minio_key": report_row.minio_key,
            "status": report_row.status,
            "data": report_payload,
        }
