"""
Documents router — upload, list, status, detail, delete.
"""

from __future__ import annotations

import json
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, UploadFile
from loguru import logger
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from api.core.dependencies import get_current_user, get_db, require_permission
from api.core.exceptions import NotFoundException, ValidationException
from api.models.audit_log import AuditLog
from api.models.chunk import Chunk
from api.models.document import Document
from api.schemas.document import (
    DocumentDetailResponse,
    DocumentListItem,
    DocumentListResponse,
    DocumentStatusResponse,
    DocumentUploadResponse,
)
from api.utils.file_utils import compute_content_hash, is_temporary_system_filename, validate_file
from api.utils.s3_client import delete_file, upload_file

router = APIRouter(prefix="/documents", tags=["Documents"])


def _visible_document_conditions(tenant_id: str):
    return (
        Document.tenant_id == tenant_id,
        Document.is_deleted == False,
        Document.filename.not_ilike(".tmp%"),
        Document.filename.not_ilike("~$%"),
    )


@router.post("/upload", response_model=DocumentUploadResponse, status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    document_type: str = Form("OTHER"),
    metadata: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_permission("documents:write")),
):
    """Upload a document for processing."""
    content = await file.read()
    filename = file.filename or "unknown"

    if is_temporary_system_filename(filename):
        raise ValidationException("Temporary or hidden system files cannot be uploaded")

    valid, file_type, error = validate_file(content, filename)
    if not valid:
        raise ValidationException(error)

    content_hash = compute_content_hash(content)
    tenant_id = current_user["tid"]

    # Check for duplicate
    existing = await db.execute(
        select(Document).where(
            Document.tenant_id == tenant_id,
            Document.content_hash == content_hash,
            Document.is_deleted == False,
        )
    )
    if existing.scalar_one_or_none():
        raise ValidationException("A document with identical content already exists")

    # Upload to S3
    s3_key = f"documents/{tenant_id}/{content_hash}/{filename}"
    uploaded_to_s3 = False

    try:
        await upload_file(content, s3_key, content_type=file.content_type or "application/octet-stream")
        uploaded_to_s3 = True

        doc_metadata = {}
        if metadata:
            try:
                doc_metadata = json.loads(metadata)
            except json.JSONDecodeError:
                raise ValidationException("Invalid metadata JSON")

        # Create DB record
        doc = Document(
            tenant_id=tenant_id,
            uploaded_by=current_user["sub"],
            filename=filename,
            file_type=file_type,
            file_size_bytes=len(content),
            content_hash=content_hash,
            s3_key=s3_key,
            status="PENDING",
            compliance_category=document_type,
            doc_metadata=doc_metadata,
        )
        db.add(doc)
        await db.flush()

        # Audit log
        audit = AuditLog(
            tenant_id=tenant_id,
            user_id=current_user["sub"],
            user_email=current_user.get("email"),
            user_role=current_user.get("role"),
            action="DOCUMENT_UPLOADED",
            resource_type="DOCUMENT",
            resource_id=doc.id,
            details={
                "filename": filename,
                "file_type": file_type,
                "file_size_bytes": len(content),
                "document_type": document_type,
            },
        )
        db.add(audit)
        await db.commit()
    except Exception:
        if uploaded_to_s3:
            try:
                await delete_file(s3_key)
            except Exception as cleanup_exc:
                logger.warning(f"Failed to clean up uploaded object {s3_key}: {cleanup_exc}")
        raise

    task_id: Optional[str] = None
    try:
        from worker.tasks import process_document

        task = process_document.delay(str(doc.id), str(tenant_id))
        task_id = task.id
    except Exception as exc:
        # Keep upload successful even if queue dispatch fails; status endpoint will surface failures.
        logger.warning(f"Failed to enqueue processing task for document {doc.id}: {exc}")

    return DocumentUploadResponse(
        document_id=str(doc.id),
        filename=doc.filename,
        status=doc.status,
        task_id=task_id,
    )


@router.get("", response_model=DocumentListResponse)
async def list_documents(
    page: int = 1,
    page_size: int = 20,
    status: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_permission("documents:read")),
):
    """List all documents for the tenant."""
    tenant_id = current_user["tid"]

    base = select(Document).where(*_visible_document_conditions(tenant_id))
    if status:
        base = base.where(Document.status == status)

    count_stmt = select(func.count()).select_from(base.subquery())
    total = (await db.execute(count_stmt)).scalar() or 0

    stmt = base.order_by(Document.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(stmt)
    docs = result.scalars().all()

    from api.services.ingestion.question_suggester import suggest_questions

    completed_doc_ids = [d.id for d in docs if d.status in {"COMPLETED", "READY"}]
    chunk_map: dict[str, list[dict]] = {}

    if completed_doc_ids:
        ranked_chunks = (
            select(
                Chunk.document_id.label("document_id"),
                Chunk.original_text.label("original_text"),
                Chunk.section_title.label("section_title"),
                func.row_number().over(
                    partition_by=Chunk.document_id,
                    order_by=Chunk.chunk_index,
                ).label("row_number"),
            )
            .where(Chunk.document_id.in_(completed_doc_ids))
            .subquery()
        )

        chunk_rows = await db.execute(
            select(
                ranked_chunks.c.document_id,
                ranked_chunks.c.original_text,
                ranked_chunks.c.section_title,
            )
            .where(ranked_chunks.c.row_number <= 8)
            .order_by(ranked_chunks.c.document_id, ranked_chunks.c.row_number)
        )

        for row in chunk_rows:
            document_id = str(row.document_id)
            chunk_map.setdefault(document_id, []).append(
                {
                    "text": row.original_text or "",
                    "section_title": row.section_title,
                }
            )

    items = [
        DocumentListItem(
            id=str(d.id),
            filename=d.filename,
            file_type=d.file_type,
            file_size_bytes=d.file_size_bytes,
            status=d.status,
            page_count=d.page_count,
            chunk_count=d.chunk_count,
            compliance_category=d.compliance_category,
            suggested_questions=suggest_questions(
                d.filename,
                d.compliance_category,
                chunk_map.get(str(d.id), []),
            ) if d.status in {"COMPLETED", "READY"} else [],
            created_at=d.created_at,
        )
        for d in docs
    ]
    return DocumentListResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/{document_id}", response_model=DocumentDetailResponse)
async def get_document(
    document_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_permission("documents:read")),
):
    result = await db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.tenant_id == current_user["tid"],
            Document.is_deleted == False,
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise NotFoundException("Document not found")

    # Count chunks
    chunk_count = (await db.execute(
        select(func.count()).select_from(Chunk).where(Chunk.document_id == doc.id)
    )).scalar() or 0

    return DocumentDetailResponse(
        id=str(doc.id),
        filename=doc.filename,
        file_type=doc.file_type,
        file_size_bytes=doc.file_size_bytes,
        status=doc.status,
        page_count=doc.page_count,
        compliance_category=doc.compliance_category,
        pii_summary=doc.pii_summary,
        chunk_count=chunk_count,
        metadata=doc.doc_metadata or {},
        created_at=doc.created_at,
        uploaded_by=str(doc.uploaded_by) if doc.uploaded_by else None,
    )


@router.get("/{document_id}/status", response_model=DocumentStatusResponse)
async def get_document_status(
    document_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_permission("documents:read")),
):
    result = await db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.tenant_id == current_user["tid"],
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise NotFoundException("Document not found")

    chunk_count = (await db.execute(
        select(func.count()).select_from(Chunk).where(Chunk.document_id == doc.id)
    )).scalar() or 0

    progress_map = {
        "PENDING": 0,
        "UPLOADING": 5,
        "PROCESSING": 40,
        "CHUNKING": 70,
        "INDEXING": 90,
        "COMPLETED": 100,
        "READY": 100,
        "FAILED": 0,
    }

    return DocumentStatusResponse(
        document_id=str(doc.id),
        status=doc.status,
        progress=progress_map.get(doc.status, 0),
        chunk_count=chunk_count,
        pii_summary=doc.pii_summary or {},
        error_message=doc.error_message,
    )


@router.delete("/{document_id}", status_code=204)
async def delete_document(
    document_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_permission("documents:delete")),
):
    result = await db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.tenant_id == current_user["tid"],
            Document.is_deleted == False,
        )
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise NotFoundException("Document not found")

    doc.is_deleted = True

    try:
        from api.services.ingestion.indexer import delete_document_vectors

        delete_document_vectors(str(doc.id), str(current_user["tid"]))
    except Exception as exc:
        logger.warning(f"Failed to delete Qdrant vectors for document {doc.id}: {exc}")

    try:
        await delete_file(doc.s3_key)
    except Exception as exc:
        logger.warning(f"Failed to delete document object {doc.s3_key}: {exc}")

    audit = AuditLog(
        tenant_id=current_user["tid"],
        user_id=current_user["sub"],
        user_email=current_user.get("email"),
        user_role=current_user.get("role"),
        action="DOCUMENT_DELETED",
        resource_type="DOCUMENT",
        resource_id=doc.id,
    )
    db.add(audit)
    await db.commit()
