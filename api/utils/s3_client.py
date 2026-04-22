"""
MinIO / S3-compatible object storage client.
Upload, download, delete, and presigned URL generation.
Uses the minio Python SDK.
"""

from __future__ import annotations

import asyncio
import io
from datetime import timedelta
from typing import Optional

from loguru import logger
from minio import Minio
from minio.error import S3Error

from api.core.config import get_settings

settings = get_settings()


def _get_client(
    endpoint: Optional[str] = None,
    secure: Optional[bool] = None,
    region: Optional[str] = None,
) -> Minio:
    return Minio(
        endpoint=endpoint or settings.MINIO_ENDPOINT,
        access_key=settings.MINIO_ACCESS_KEY,
        secret_key=settings.MINIO_SECRET_KEY,
        secure=settings.MINIO_USE_SSL if secure is None else secure,
        region=region or settings.MINIO_REGION,
    )


async def ensure_bucket(bucket: Optional[str] = None) -> None:
    """Create bucket if it doesn't exist."""
    bucket = bucket or settings.MINIO_BUCKET_DOCUMENTS
    client = _get_client()

    def _ensure():
        if not client.bucket_exists(bucket):
            client.make_bucket(bucket)
            logger.info(f"Created MinIO bucket: {bucket}")

    await asyncio.to_thread(_ensure)


async def upload_file(
    content: bytes,
    key: str,
    content_type: str = "application/octet-stream",
    bucket: Optional[str] = None,
) -> str:
    """Upload bytes to MinIO, returns the key."""
    bucket = bucket or settings.MINIO_BUCKET_DOCUMENTS
    client = _get_client()

    def _upload():
        client.put_object(
            bucket_name=bucket,
            object_name=key,
            data=io.BytesIO(content),
            length=len(content),
            content_type=content_type,
        )

    await asyncio.to_thread(_upload)
    logger.debug(f"Uploaded minio://{bucket}/{key} ({len(content)} bytes)")
    return key


async def download_file(key: str, bucket: Optional[str] = None) -> bytes:
    """Download file from MinIO as bytes."""
    bucket = bucket or settings.MINIO_BUCKET_DOCUMENTS
    client = _get_client()

    def _download():
        response = client.get_object(bucket_name=bucket, object_name=key)
        try:
            return response.read()
        finally:
            response.close()
            response.release_conn()

    return await asyncio.to_thread(_download)


async def delete_file(key: str, bucket: Optional[str] = None) -> None:
    bucket = bucket or settings.MINIO_BUCKET_DOCUMENTS
    client = _get_client()
    await asyncio.to_thread(client.remove_object, bucket, key)
    logger.debug(f"Deleted minio://{bucket}/{key}")


async def generate_presigned_url(key: str, expires_in: int = 3600, bucket: Optional[str] = None) -> str:
    """Generate a presigned download URL."""
    bucket = bucket or settings.MINIO_BUCKET_DOCUMENTS
    client = _get_client(
        endpoint=getattr(settings, "MINIO_PUBLIC_ENDPOINT", settings.MINIO_ENDPOINT),
        secure=getattr(settings, "MINIO_PUBLIC_USE_SSL", settings.MINIO_USE_SSL),
        region=getattr(settings, "MINIO_REGION", "us-east-1"),
    )

    def _presign():
        return client.presigned_get_object(
            bucket_name=bucket,
            object_name=key,
            expires=timedelta(seconds=expires_in),
        )

    return await asyncio.to_thread(_presign)


async def list_objects(prefix: str = "", bucket: Optional[str] = None) -> list[dict]:
    """List objects under a prefix."""
    bucket = bucket or settings.MINIO_BUCKET_DOCUMENTS
    client = _get_client()

    def _list():
        items = []
        for obj in client.list_objects(bucket, prefix=prefix, recursive=True):
            items.append({"key": obj.object_name, "size": obj.size, "last_modified": obj.last_modified})
        return items

    return await asyncio.to_thread(_list)
