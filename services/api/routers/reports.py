from __future__ import annotations

import logging
from typing import Optional
import boto3
from botocore.client import Config
from fastapi import APIRouter, Depends, HTTPException, Query, Security
from fastapi.responses import HTMLResponse, Response
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from market_ai.db.session import get_db
from market_ai.db.models import Report, User
from market_ai.security.auth import get_current_user, require_admin_user
from market_ai.reporting.generator import ReportGenerator
from config.settings import get_settings

logger = logging.getLogger(__name__)
router = APIRouter()
settings = get_settings()


@router.post("/daily/generate", status_code=202)
async def generate_daily_report(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin_user),
):
    """
    Triggers the generation of the Daily Intelligence Report,
    storing metadata in PostgreSQL and uploading JSON/HTML artifacts to MinIO.
    """
    try:
        generator = ReportGenerator(db)
        result = await generator.generate_daily_report()
        return {
            "status": "success",
            "message": "Daily Intelligence Report generated and uploaded to MinIO.",
            "report_id": result["report_id"],
            "report_date": result["report_date"],
            "minio_key": result["minio_key"],
        }
    except Exception as exc:
        logger.exception("Failed to generate Daily Intelligence Report: %s", exc)
        raise HTTPException(status_code=500, detail=f"Generation failed: {exc}")


@router.get("")
async def list_reports(
    report_type: Optional[str] = Query(None, description="Filter by report_type"),
    db: AsyncSession = Depends(get_db),
):
    """
    List past generated reports (Historical Report Browser).
    """
    stmt = select(Report).order_by(desc(Report.report_date))
    if report_type:
        stmt = stmt.where(Report.report_type == report_type)
    result = await db.execute(stmt)
    rows = result.scalars().all()
    return [
        {
            "id": r.id,
            "report_date": r.report_date.isoformat(),
            "report_type": r.report_type,
            "minio_key": r.minio_key,
            "status": r.status,
            "summary_metadata": r.report_metadata,
        }
        for r in rows
    ]


@router.get("/{report_id}")
async def get_report_metadata(
    report_id: int,
    db: AsyncSession = Depends(get_db),
):
    """
    Get detailed report metadata.
    """
    result = await db.execute(select(Report).where(Report.id == report_id))
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Report ID {report_id} not found.")
    return {
        "id": row.id,
        "report_date": row.report_date.isoformat(),
        "report_type": row.report_type,
        "minio_key": row.minio_key,
        "status": row.status,
        "summary_metadata": row.report_metadata,
    }


@router.get("/{report_id}/content")
async def get_report_content(
    report_id: int,
    format: str = Query("html", description="html | json"),
    db: AsyncSession = Depends(get_db),
):
    """
    Fetches the actual report artifact content (JSON or interactive HTML) from MinIO.
    """
    result = await db.execute(select(Report).where(Report.id == report_id))
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Report ID {report_id} not found.")

    try:
        s3 = boto3.client(
            "s3",
            endpoint_url=f"http://{settings.minio_endpoint}",
            aws_access_key_id=settings.minio_access_key,
            aws_secret_access_key=settings.minio_secret_key,
            config=Config(signature_version="s3v4"),
        )
        
        # Decide S3 key based on format
        key = row.minio_key
        if format == "html":
            # If html, use .html key
            key = key.replace(".json", ".html")

        s3_obj = s3.get_object(Bucket=settings.minio_bucket, Key=key)
        body = s3_obj["Body"].read().decode("utf-8")

        if format == "html":
            return HTMLResponse(content=body)
        else:
            return Response(content=body, media_type="application/json")

    except Exception as exc:
        logger.error("Failed to retrieve report content from MinIO: %s", exc)
        if format == "html":
            fallback_html = f"""
            <html>
            <body style="font-family: sans-serif; padding: 20px; background: #0f172a; color: #f87171;">
                <h3 style="color: #ef4444;">Report Load Failed</h3>
                <p>Failed to fetch content from MinIO artifact storage.</p>
                <p style="color: #94a3b8; font-size: 12px;">Error details: {exc}</p>
                <hr style="border-color: rgba(255,255,255,0.1);">
                <p style="color: #64748b; font-size: 11px;">This is a fallback response from the API because the storage service could not be reached or the file is missing.</p>
            </body>
            </html>
            """
            return HTMLResponse(content=fallback_html)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch content from MinIO artifact storage: {exc}",
        )


@router.get("/{report_id}/export")
async def export_report_file(
    report_id: int,
    db: AsyncSession = Depends(get_db),
):
    """
    Exports and downloads the report as an HTML file attachment.
    """
    result = await db.execute(select(Report).where(Report.id == report_id))
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Report ID {report_id} not found.")

    try:
        s3 = boto3.client(
            "s3",
            endpoint_url=f"http://{settings.minio_endpoint}",
            aws_access_key_id=settings.minio_access_key,
            aws_secret_access_key=settings.minio_secret_key,
            config=Config(signature_version="s3v4"),
        )
        
        html_key = row.minio_key.replace(".json", ".html")
        s3_obj = s3.get_object(Bucket=settings.minio_bucket, Key=html_key)
        body = s3_obj["Body"].read()

        filename = f"StockAI_Report_{row.report_date.strftime('%Y%m%d')}.html"
        headers = {"Content-Disposition": f"attachment; filename={filename}"}
        return Response(content=body, media_type="text/html", headers=headers)

    except Exception as exc:
        logger.error("Export failed: %s", exc)
        raise HTTPException(status_code=500, detail=f"Export failed: {exc}")
