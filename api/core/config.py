"""
EHCA — Central Configuration via Pydantic Settings.
All thresholds and secrets are configurable via environment variables.
"""

from __future__ import annotations

import json
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Application ──
    APP_NAME: str = "EHCA"
    APP_VERSION: str = "1.0.0"
    API_V1_PREFIX: str = "/api/v1"
    DEBUG: bool = False

    # ── CORS ──
    CORS_ORIGINS: List[str] = ["http://localhost:8501", "http://frontend:8501"]

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors(cls, v):
        if isinstance(v, str):
            try:
                return json.loads(v)
            except json.JSONDecodeError:
                return [i.strip() for i in v.split(",")]
        return v

    # ── Security / JWT ──
    JWT_SECRET_KEY: str = "change-this-to-a-random-64-char-string-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    @field_validator("JWT_SECRET_KEY")
    @classmethod
    def validate_jwt_secret(cls, value: str) -> str:
        if not value or value == "change-this-to-a-random-64-char-string-in-production":
            raise ValueError("JWT_SECRET_KEY must be set to a strong non-placeholder value")
        if len(value) < 32:
            raise ValueError("JWT_SECRET_KEY must be at least 32 characters long")
        return value

    # ── Database ──
    DATABASE_URL: str = "postgresql+asyncpg://ehca:ehca_password@postgres:5432/ehca_db"
    DATABASE_SYNC_URL: str = "postgresql://ehca:ehca_password@postgres:5432/ehca_db"
    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 10

    # ── Redis ──
    REDIS_URL: str = "redis://:redis_password@redis:6379/0"

    # ── Celery ──
    CELERY_BROKER_URL: str = "redis://:redis_password@redis:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://:redis_password@redis:6379/2"

    # ── Vector DB ──
    VECTOR_DB_TYPE: str = "qdrant"
    QDRANT_URL: str = "http://qdrant:6333"
    QDRANT_COLLECTION: str = "ehca_chunks"

    # ── Object Storage (MinIO / S3) ──
    MINIO_ENDPOINT: str = "minio:9000"
    MINIO_PUBLIC_ENDPOINT: str = "localhost:9000"
    MINIO_ACCESS_KEY: str = "minioadmin"
    MINIO_SECRET_KEY: str = "minioadmin"
    MINIO_REGION: str = "us-east-1"
    MINIO_BUCKET_DOCUMENTS: str = "ehca-documents"
    MINIO_BUCKET_REPORTS: str = "ehca-reports"
    MINIO_USE_SSL: bool = False
    MINIO_PUBLIC_USE_SSL: bool = False

    # ── LLM ──
    LLM_PROVIDER: str = "groq"
    LLM_BASE_URL: str = "https://api.groq.com/openai/v1"
    LLM_API_KEY: str = ""
    GROQ_API_KEY: str = ""
    LLM_MODEL: str = "llama-3.3-70b-versatile"
    LLM_TEMPERATURE: float = 0.1
    LLM_MAX_TOKENS: int = 4096
    LLM_MAX_RETRIES: int = 3

    @field_validator("LLM_API_KEY", mode="before")
    @classmethod
    def resolve_llm_key(cls, v, info):
        """Fall back to GROQ_API_KEY if LLM_API_KEY not set."""
        if v:
            return v
        groq_key = info.data.get("GROQ_API_KEY") or info.data.get("groq_api_key", "")
        return groq_key

    # ── Embeddings ──
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    EMBEDDING_DIMENSION: int = 384
    EMBEDDING_BATCH_SIZE: int = 32

    # ── Reranker ──
    RERANKER_MODEL: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    RERANKER_TOP_K: int = 5

    # ── Chunking ──
    CHUNK_MIN_SIZE: int = 100
    CHUNK_SIZE: int = 1000
    CHUNK_MAX_SIZE: int = 1000
    CHUNK_OVERLAP: int = 100
    SIMILARITY_THRESHOLD: float = 0.3

    # ── Contextual Enrichment ──
    CONTEXTUAL_ENRICHMENT_MAX_LLM_CHUNKS: int = 25

    # ── Retrieval ──
    HYBRID_SEARCH_TOP_K: int = 20
    RELEVANCE_THRESHOLD: float = 0.5
    RRF_K: int = 60

    # ── PII ──
    PII_REDACTION_MODE: str = "MASK"
    PII_DETECTION_LANGUAGE: str = "en"

    # ── Rate Limiting (per minute per tenant) ──
    RATE_LIMIT_DEFAULT: int = 100
    RATE_LIMIT_UPLOAD: int = 20
    RATE_LIMIT_QUERY: int = 30
    RATE_LIMIT_REPORT: int = 5

    # ── Logging ──
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"

    # ── Data Retention (days) ──
    RETENTION_DOCUMENTS_DAYS: int = 365
    RETENTION_QUERIES_DAYS: int = 180
    RETENTION_AUDIT_LOGS_DAYS: int = 2555

    # ── Upload Limits ──
    MAX_FILE_SIZE_MB: int = 50
    MAX_BATCH_SIZE_MB: int = 500


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
