"""
EHCA — Enterprise Healthcare Compliance Analyzer
FastAPI application factory.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.core.config import get_settings
from api.core.database import close_db, init_db
from api.core.logging_config import setup_logging
from api.core.middleware import (
    ErrorHandlingMiddleware,
    InputSanitizationMiddleware,
    RateLimitMiddleware,
    RequestIDMiddleware,
    RequestLoggingMiddleware,
    TenantContextMiddleware,
)
from api.routers import admin, auth, documents, health, queries, reports
from api.services.ingestion.embedder import get_embedding_dimension
from api.utils.s3_client import ensure_bucket

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup / shutdown lifecycle."""
    setup_logging()
    await init_db()
    # Ensure MinIO buckets exist
    try:
        await ensure_bucket(settings.MINIO_BUCKET_DOCUMENTS)
        await ensure_bucket(settings.MINIO_BUCKET_REPORTS)
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"MinIO bucket init: {e}")
    try:
        await asyncio.to_thread(get_embedding_dimension)
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"Embedding model warmup: {e}")
    yield
    await close_db()


def create_app() -> FastAPI:
    app = FastAPI(
        title="Enterprise Healthcare Compliance Analyzer",
        description="Agentic RAG-powered healthcare compliance analysis platform",
        version="1.0.0",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # ── CORS ────────────────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Custom middleware (outermost first) ──────────────────────────────
    app.add_middleware(ErrorHandlingMiddleware)
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(InputSanitizationMiddleware)
    app.add_middleware(TenantContextMiddleware)
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(RequestIDMiddleware)

    # ── Routers ─────────────────────────────────────────────────────────
    app.include_router(health.router, prefix="/api/v1")
    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(documents.router, prefix="/api/v1")
    app.include_router(queries.router, prefix="/api/v1")
    app.include_router(reports.router, prefix="/api/v1")
    app.include_router(admin.router, prefix="/api/v1")

    return app


app = create_app()
