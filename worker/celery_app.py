"""
Celery application configuration.
"""

from __future__ import annotations

from celery import Celery

from api.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "ehca_worker",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_soft_time_limit=600,
    task_time_limit=900,
    task_default_queue="ehca_default",
    task_routes={
        "worker.tasks.process_document": {"queue": "ehca_ingestion"},
        "worker.tasks.generate_report_task": {"queue": "ehca_reports"},
    },
    beat_schedule={
        "cleanup-expired-tokens": {
            "task": "worker.tasks.cleanup_expired_tokens",
            "schedule": 3600.0,  # every hour
        },
    },
)

celery_app.autodiscover_tasks(["worker"])
