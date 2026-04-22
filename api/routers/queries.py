"""
Queries router — submit compliance questions, view history, provide feedback.
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from api.core.dependencies import get_current_user, get_db, require_permission
from api.core.exceptions import NotFoundException
from api.models.audit_log import AuditLog
from api.models.query import Query, QueryFeedback
from api.schemas.query import (
    FeedbackRequest,
    QueryHistoryItem,
    QueryHistoryResponse,
    QueryRequest,
    QueryResponse,
)
from api.schemas.common import MessageResponse
from api.services.query_orchestrator import execute_query

router = APIRouter(prefix="/queries", tags=["Queries"])


@router.post("", response_model=QueryResponse)
async def submit_query(
    body: QueryRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_permission("queries:write")),
):
    """Submit a healthcare compliance query through the Agentic RAG pipeline."""
    result = await execute_query(
        db=db,
        question=body.question,
        tenant_id=current_user["tid"],
        user_id=current_user["sub"],
        document_ids=body.filters.document_ids if body.filters else None,
        enable_reranking=body.options.enable_reranking if body.options else True,
        enable_verification=body.options.enable_verification if body.options else True,
        top_k=body.options.top_k if body.options else 10,
    )

    # Audit
    audit = AuditLog(
        tenant_id=current_user["tid"],
        user_id=current_user["sub"],
        user_email=current_user.get("email"),
        user_role=current_user.get("role"),
        action="QUERY_SUBMITTED",
        resource_type="QUERY",
        resource_id=result.get("query_id"),
        details={"question": body.question[:200]},
    )
    db.add(audit)
    await db.commit()

    return QueryResponse(**result)


@router.get("", response_model=QueryHistoryResponse)
async def get_query_history(
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_permission("queries:read")),
):
    """Get query history for the current user."""
    tenant_id = current_user["tid"]
    user_id = current_user["sub"]

    base = select(Query).where(Query.tenant_id == tenant_id, Query.user_id == user_id)

    total = (await db.execute(select(func.count()).select_from(base.subquery()))).scalar() or 0

    stmt = base.order_by(Query.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(stmt)
    queries = result.scalars().all()

    items = [
        QueryHistoryItem(
            id=str(q.id),
            question=q.question,
            answer=q.answer[:200] + "..." if q.answer and len(q.answer) > 200 else q.answer,
            confidence_score=q.confidence_score,
            created_at=q.created_at,
        )
        for q in queries
    ]

    return QueryHistoryResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/{query_id}", response_model=QueryResponse)
async def get_query_detail(
    query_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_permission("queries:read")),
):
    result = await db.execute(
        select(Query).where(
            Query.id == query_id,
            Query.tenant_id == current_user["tid"],
        )
    )
    q = result.scalar_one_or_none()
    if not q:
        raise NotFoundException("Query not found")

    metadata = q.query_metadata or {}

    return QueryResponse(
        query_id=str(q.id),
        question=q.question,
        answer=q.answer or "",
        confidence={"overall": q.confidence_score or 0.0},
        citations=q.citations or [],
        verification=q.verification_results or {},
        metadata={
            "processing_time_ms": metadata.get("processing_time_ms", 0),
            "evidence_chunks_used": metadata.get("chunks_after_crag", 0),
            "domain": metadata.get("domain", "general_compliance"),
            "query_type": metadata.get("query_type", "factual"),
        },
    )


@router.delete("/{query_id}", status_code=204)
async def delete_query(
    query_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_permission("queries:write")),
):
    result = await db.execute(
        select(Query).where(
            Query.id == query_id,
            Query.tenant_id == current_user["tid"],
            Query.user_id == current_user["sub"],
        )
    )
    query = result.scalar_one_or_none()
    if not query:
        raise NotFoundException("Query not found")

    audit = AuditLog(
        tenant_id=current_user["tid"],
        user_id=current_user["sub"],
        user_email=current_user.get("email"),
        user_role=current_user.get("role"),
        action="QUERY_DELETED",
        resource_type="QUERY",
        resource_id=query.id,
        details={"question": query.question[:200]},
    )
    db.add(audit)
    await db.delete(query)
    await db.commit()


@router.post("/{query_id}/feedback", response_model=MessageResponse)
async def submit_feedback(
    query_id: str,
    body: FeedbackRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_permission("queries:write")),
):
    """Submit feedback on a query response."""
    result = await db.execute(
        select(Query).where(
            Query.id == query_id,
            Query.tenant_id == current_user["tid"],
        )
    )
    q = result.scalar_one_or_none()
    if not q:
        raise NotFoundException("Query not found")

    feedback = QueryFeedback(
        query_id=q.id,
        user_id=current_user["sub"],
        is_positive=body.is_positive,
        comment=body.comment,
    )
    db.add(feedback)
    await db.commit()

    return MessageResponse(message="Feedback submitted successfully")
