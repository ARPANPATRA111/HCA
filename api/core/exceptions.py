"""
Custom exception classes for structured error handling.
"""

from __future__ import annotations

from typing import Any, Optional


class EHCAException(Exception):
    """Base exception for the EHCA system."""

    def __init__(self, code: str, message: str, status_code: int = 500, details: Optional[dict[str, Any]] = None):
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}
        super().__init__(message)


class UnauthorizedException(EHCAException):
    def __init__(self, message: str = "Authentication required", details: Optional[dict] = None):
        super().__init__("UNAUTHORIZED", message, 401, details)


class ForbiddenException(EHCAException):
    def __init__(self, message: str = "Insufficient permissions", details: Optional[dict] = None):
        super().__init__("FORBIDDEN", message, 403, details)


class NotFoundException(EHCAException):
    def __init__(self, resource: str = "Resource", details: Optional[dict] = None):
        super().__init__("NOT_FOUND", f"{resource} not found", 404, details)


class ConflictException(EHCAException):
    def __init__(self, message: str = "Resource already exists", details: Optional[dict] = None):
        super().__init__("CONFLICT", message, 409, details)


class ValidationException(EHCAException):
    def __init__(self, message: str = "Validation failed", details: Optional[dict] = None):
        super().__init__("VALIDATION_ERROR", message, 422, details)


class RateLimitException(EHCAException):
    def __init__(self, retry_after: int = 60, details: Optional[dict] = None):
        super().__init__(
            "RATE_LIMIT_EXCEEDED",
            "Too many requests. Please try again later.",
            429,
            {**(details or {}), "retry_after": retry_after},
        )


class DocumentProcessingException(EHCAException):
    def __init__(self, message: str = "Document processing failed", details: Optional[dict] = None):
        super().__init__("DOCUMENT_PROCESSING_ERROR", message, 500, details)


class LLMException(EHCAException):
    def __init__(self, message: str = "LLM service unavailable", details: Optional[dict] = None):
        super().__init__("LLM_ERROR", message, 503, details)


class AccountLockedException(EHCAException):
    def __init__(self, message: str = "Account locked. Try again after 15 minutes.", details: Optional[dict] = None):
        super().__init__("ACCOUNT_LOCKED", message, 423, details)


class InsufficientEvidenceException(EHCAException):
    def __init__(self, details: Optional[dict] = None):
        super().__init__(
            "INSUFFICIENT_EVIDENCE",
            "Insufficient evidence in uploaded documents to answer this question.",
            200,
            details,
        )
