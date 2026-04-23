"""Reports router — generate, list, fetch, and delete compliance reports."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from loguru import logger
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from api.core.config import get_settings
from api.core.dependencies import get_current_user, get_db, require_permission
from api.core.exceptions import NotFoundException
from api.models.report import Report
from api.schemas.report import (
    ReportListItem,
    ReportListResponse,
    ReportRequest,
    ReportResponse,
)
from api.services.reporting.report_generator import generate_report
from api.utils.s3_client import delete_file, generate_presigned_url

router = APIRouter(prefix="/reports", tags=["Reports"])
settings = get_settings()


REPORT_TYPE_ALIASES = {
    "summary": "compliance_summary",
    "compliance-summary": "compliance_summary",
}


def _build_report_config(body: ReportRequest) -> dict:
    config = dict(body.config or {})

    if body.document_ids:
        config["document_ids"] = body.document_ids
    if body.compliance_framework:
        config["compliance_framework"] = body.compliance_framework
    if body.custom_questions:
        config["custom_questions"] = body.custom_questions

    return config


def _normalize_report_type(report_type: str) -> str:
    normalized = (report_type or "compliance_summary").strip().lower()
    return REPORT_TYPE_ALIASES.get(normalized, normalized)


def _resolve_report_title(body: ReportRequest, normalized_report_type: str) -> str:
    if body.title and body.title.strip():
        return body.title.strip()

    return normalized_report_type.replace("_", " ").title() + " Report"


def _normalize_file_format(file_format: str) -> str:
    normalized = (file_format or "pdf").strip().lower()
    if normalized not in {"pdf", "txt"}:
        return "pdf"
    return normalized


@router.post("", response_model=ReportResponse, status_code=201)
async def create_report(
    body: ReportRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_permission("reports:generate")),
):
    """Generate a new compliance report."""
    normalized_report_type = _normalize_report_type(body.report_type)
    report = await generate_report(
        db=db,
        tenant_id=current_user["tid"],
        user_id=current_user["sub"],
        title=_resolve_report_title(body, normalized_report_type),
        report_type=normalized_report_type,
        file_format=_normalize_file_format(body.file_format),
        config=_build_report_config(body),
    )
    await db.commit()

    download_url = (
        await generate_presigned_url(report.s3_key, bucket=settings.MINIO_BUCKET_REPORTS)
        if report.s3_key
        else None
    )

    return ReportResponse(
        id=str(report.id),
        title=report.title,
        report_type=report.report_type,
        file_format=report.file_format,
        status=report.status,
        download_url=download_url,
        created_at=report.created_at,
    )


@router.delete("/{report_id}", status_code=204)
async def delete_report(
    report_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_permission("reports:delete")),
):
    result = await db.execute(
        select(Report).where(Report.id == report_id, Report.tenant_id == current_user["tid"])
    )
    report = result.scalar_one_or_none()
    if not report:
        raise NotFoundException("Report not found")

    if report.s3_key:
        try:
            await delete_file(report.s3_key, bucket=settings.MINIO_BUCKET_REPORTS)
        except Exception as exc:
            logger.warning(f"Failed to delete report object {report.s3_key}: {exc}")

    await db.delete(report)
    await db.commit()


@router.get("", response_model=ReportListResponse)
async def list_reports(
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_permission("reports:read")),
):
    tenant_id = current_user["tid"]

    total = (await db.execute(
        select(func.count()).select_from(Report).where(Report.tenant_id == tenant_id)
    )).scalar() or 0

    stmt = (
        select(Report)
        .where(Report.tenant_id == tenant_id)
        .order_by(Report.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    result = await db.execute(stmt)
    reports = result.scalars().all()

    items = []
    for report in reports:
        download_url = (
            await generate_presigned_url(report.s3_key, bucket=settings.MINIO_BUCKET_REPORTS)
            if report.s3_key
            else None
        )
        items.append(
            ReportListItem(
                id=str(report.id),
                title=report.title,
                report_type=report.report_type,
                file_format=report.file_format,
                status=report.status,
                created_at=report.created_at,
                download_url=download_url,
            )
        )

    return ReportListResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/{report_id}", response_model=ReportResponse)
async def get_report(
    report_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_permission("reports:read")),
):
    result = await db.execute(
        select(Report).where(Report.id == report_id, Report.tenant_id == current_user["tid"])
    )
    report = result.scalar_one_or_none()
    if not report:
        raise NotFoundException("Report not found")

    download_url = (
        await generate_presigned_url(report.s3_key, bucket=settings.MINIO_BUCKET_REPORTS)
        if report.s3_key
        else None
    )

    return ReportResponse(
        id=str(report.id),
        title=report.title,
        report_type=report.report_type,
        file_format=report.file_format,
        status=report.status,
        download_url=download_url,
        created_at=report.created_at,
    )
