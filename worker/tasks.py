"""
Celery tasks — document processing pipeline and report generation.
"""

from __future__ import annotations

import asyncio
import os
from typing import Any

from celery.signals import worker_process_shutdown
from loguru import logger

from worker.celery_app import celery_app


_task_loop: asyncio.AbstractEventLoop | None = None
_task_loop_pid: int | None = None


def _get_task_loop() -> asyncio.AbstractEventLoop:
    """Reuse one event loop per Celery child process.

    Celery prefork workers execute tasks in long-lived child processes. Recreating
    a new asyncio event loop for every task makes async DB connections from a prior
    task unusable on the next one, which leaves documents stuck in PENDING.
    """
    global _task_loop, _task_loop_pid

    pid = os.getpid()
    if _task_loop is None or _task_loop_pid != pid or _task_loop.is_closed():
        _task_loop = asyncio.new_event_loop()
        _task_loop_pid = pid

    asyncio.set_event_loop(_task_loop)
    return _task_loop


def _run_async(coro):
    """Run an async function from sync Celery task context."""
    loop = _get_task_loop()
    return loop.run_until_complete(coro)


@worker_process_shutdown.connect
def _close_task_loop(**_: Any) -> None:
    global _task_loop, _task_loop_pid

    if _task_loop is not None and not _task_loop.is_closed():
        _task_loop.close()

    _task_loop = None
    _task_loop_pid = None


@celery_app.task(bind=True, name="worker.tasks.process_document", max_retries=3)
def process_document(self, document_id: str, tenant_id: str) -> dict:
    """
    Full document ingestion pipeline:
    1. Download from S3
    2. Extract text
    3. PII detection & redaction
    4. Chunking
    5. Contextual enrichment
    6. Embedding
    7. Indexing in Qdrant
    8. Update DB status
    """
    logger.info(f"[Task] Processing document {document_id}")

    async def _process():
        from sqlalchemy import select

        from api.core.config import get_settings
        from api.core.database import async_session_factory
        from api.models.chunk import Chunk
        from api.models.document import Document
        from api.services.ingestion.chunker import chunk_pages
        from api.services.ingestion.contextual_enricher import enrich_chunks
        from api.services.ingestion.embedder import embed_texts, get_embedding_dimension
        from api.services.ingestion.file_processor import extract_text
        from api.services.ingestion.indexer import ensure_collection, index_chunks
        from api.services.ingestion.pii_detector import PIIDetector
        from api.services.ingestion.question_suggester import suggest_questions
        from api.utils.s3_client import download_file

        settings = get_settings()

        async with async_session_factory() as db:
            # Fetch document
            result = await db.execute(select(Document).where(Document.id == document_id))
            doc = result.scalar_one_or_none()
            if not doc:
                logger.error(f"Document {document_id} not found")
                return {"status": "error", "message": "Document not found"}

            try:
                doc.status = "PROCESSING"
                await db.commit()

                # 1. Download from S3
                content = await download_file(doc.s3_key)
                logger.info(f"Downloaded {len(content)} bytes from S3")

                # 2. Extract text
                pages = extract_text(content, doc.file_type)

                # 3. PII detection
                pii_detector = PIIDetector(redaction_mode=settings.PII_REDACTION_MODE)
                all_detections = []
                for page in pages:
                    redacted_text, detections = pii_detector.redact(page["text"])
                    page["text"] = redacted_text
                    all_detections.extend(detections)

                doc.pii_summary = pii_detector.summarize_detections(all_detections)

                # 4. Chunking
                doc.status = "CHUNKING"
                await db.commit()
                chunks = chunk_pages(pages)
                logger.info(f"Created {len(chunks)} chunks")

                # 5. Contextual enrichment
                chunks = await enrich_chunks(chunks, doc.filename)

                metadata = dict(doc.doc_metadata or {})
                metadata["suggested_questions"] = suggest_questions(
                    doc.filename,
                    doc.compliance_category,
                    chunks,
                )
                doc.doc_metadata = metadata
                doc.page_count = len(pages)

                # 6. Embedding
                texts_to_embed = [
                    f"{c.get('contextual_text', '')} {c['text']}" for c in chunks
                ]
                embeddings = embed_texts(texts_to_embed)

                # 7. Indexing
                doc.status = "INDEXING"
                await db.commit()
                await ensure_collection(dimension=get_embedding_dimension())
                vector_ids = index_chunks(chunks, embeddings, str(doc.id), tenant_id)

                # 8. Store chunks in DB
                for i, (chunk, vector_id) in enumerate(zip(chunks, vector_ids)):
                    db_chunk = Chunk(
                        document_id=doc.id,
                        tenant_id=tenant_id,
                        chunk_index=i,
                        original_text=chunk["text"],
                        contextual_text=chunk.get("contextual_text", ""),
                        page_number=chunk.get("page_number", 1),
                        section_title=chunk.get("section_title"),
                        word_count=max(1, len(chunk["text"].split())),
                        vector_id=vector_id,
                        chunk_metadata={
                            "char_count": chunk.get("char_count", len(chunk["text"])),
                        },
                    )
                    db.add(db_chunk)

                doc.status = "COMPLETED"
                doc.chunk_count = len(chunks)
                await db.commit()

                logger.info(f"Document {document_id} processed: {len(chunks)} chunks indexed")
                return {"status": "completed", "chunks": len(chunks)}

            except Exception as exc:
                doc.status = "FAILED"
                doc.error_message = str(exc)[:500]
                await db.commit()
                logger.error(f"Document processing failed: {exc}")
                raise self.retry(exc=exc, countdown=60 * (self.request.retries + 1))

    try:
        return _run_async(_process())
    except Exception as exc:
        logger.exception(f"Document task crashed before completion for {document_id}: {exc}")
        raise self.retry(exc=exc, countdown=60 * (self.request.retries + 1))


@celery_app.task(bind=True, name="worker.tasks.generate_report_task", max_retries=2)
def generate_report_task(self, report_id: str, tenant_id: str, user_id: str) -> dict:
    """Generate a report asynchronously."""
    logger.info(f"[Task] Generating report {report_id}")

    async def _generate():
        from sqlalchemy import select

        from api.core.config import get_settings
        from api.core.database import async_session_factory
        from api.models.report import Report

        settings = get_settings()

        async with async_session_factory() as db:
            result = await db.execute(select(Report).where(Report.id == report_id))
            report = result.scalar_one_or_none()
            if not report:
                return {"status": "error", "message": "Report not found"}

            try:
                report.status = "GENERATING"
                await db.commit()

                from api.services.reporting.report_generator import gather_report_data, render_report_output
                from api.utils.s3_client import upload_file

                data = await gather_report_data(db, tenant_id, report.report_type, report.config or {})
                content_bytes, content_type, extension, actual_file_format = render_report_output(
                    title=report.title,
                    data=data,
                    file_format=report.file_format,
                )

                from datetime import datetime, timezone

                timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
                s3_key = f"reports/{tenant_id}/{timestamp}_{report.title.replace(' ', '_')}.{extension}"
                await upload_file(
                    content_bytes,
                    s3_key,
                    content_type=content_type,
                    bucket=settings.MINIO_BUCKET_REPORTS,
                )

                report.s3_key = s3_key
                report.file_format = actual_file_format
                report.status = "READY"
                await db.commit()

                return {"status": "completed", "s3_key": s3_key}

            except Exception as exc:
                report.status = "FAILED"
                await db.commit()
                logger.error(f"Report generation failed: {exc}")
                raise self.retry(exc=exc, countdown=30)

    try:
        return _run_async(_generate())
    except Exception as exc:
        logger.exception(f"Report task crashed before completion for {report_id}: {exc}")
        raise self.retry(exc=exc, countdown=30 * (self.request.retries + 1))


@celery_app.task(name="worker.tasks.cleanup_expired_tokens")
def cleanup_expired_tokens() -> dict:
    """Periodic task to clean up expired token blacklist entries from Redis."""
    logger.info("[Task] Cleaning up expired tokens")
    # Redis TTL handles expiration automatically for blacklisted tokens
    return {"status": "ok", "message": "Token cleanup completed"}
