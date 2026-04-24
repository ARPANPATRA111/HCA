"""
API client for Streamlit frontend to communicate with the FastAPI backend.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import os

import httpx
import streamlit as st

API_BASE = os.environ.get("API_BASE_URL", "http://localhost:8000/api/v1")


def _get_headers() -> Dict[str, str]:
    token = st.session_state.get("access_token", "")
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _extract_error_message(resp: httpx.Response) -> str:
    try:
        payload = resp.json()
    except ValueError:
        payload = None

    if isinstance(payload, dict):
        error = payload.get("error")
        if isinstance(error, dict):
            message = error.get("message") or error.get("code")
            if message:
                return str(message)

        message = payload.get("message") or payload.get("detail")
        if message:
            return str(message)

    text = resp.text.strip()
    if text:
        return text

    return f"Request failed with status {resp.status_code}"


def _handle_response(resp: httpx.Response) -> Dict[str, Any]:
    if resp.status_code == 401 and st.session_state.get("access_token"):
        st.session_state.pop("access_token", None)
        st.session_state.pop("user", None)
        st.error(_extract_error_message(resp) or "Session expired. Please log in again.")
        st.stop()

    if resp.is_error:
        raise RuntimeError(_extract_error_message(resp))

    if not resp.content:
        return {}

    return resp.json()


# ── Auth ─────────────────────────────────────────────────────────────────

def register(email: str, password: str, full_name: str, organization_name: str) -> Dict[str, Any]:
    resp = httpx.post(
        f"{API_BASE}/auth/register",
        json={
            "email": email,
            "password": password,
            "full_name": full_name,
            "organization_name": organization_name,
        },
        timeout=30.0,
    )
    return _handle_response(resp)


def login(email: str, password: str) -> Dict[str, Any]:
    resp = httpx.post(f"{API_BASE}/auth/login", json={"email": email, "password": password}, timeout=30.0)
    return _handle_response(resp)


def get_profile() -> Dict[str, Any]:
    resp = httpx.get(f"{API_BASE}/auth/me", headers=_get_headers(), timeout=10.0)
    return _handle_response(resp)


# ── Documents ────────────────────────────────────────────────────────────

def upload_document(file, document_type: str = "OTHER", metadata: Optional[Dict] = None) -> Dict[str, Any]:
    token = st.session_state.get("access_token", "")
    # Accept either UploadedFile or raw bytes
    if hasattr(file, "read"):
        file_bytes = file.read()
        filename = getattr(file, "name", "document")
    else:
        file_bytes = file
        filename = "document"
    data = {"document_type": document_type}
    if metadata:
        import json as _json
        data["metadata"] = _json.dumps(metadata)
    resp = httpx.post(
        f"{API_BASE}/documents/upload",
        files={"file": (filename, file_bytes)},
        data=data,
        headers={"Authorization": f"Bearer {token}"},
        timeout=120.0,
    )
    return _handle_response(resp)


def list_documents(page: int = 1, page_size: int = 20) -> Dict[str, Any]:
    resp = httpx.get(
        f"{API_BASE}/documents",
        params={"page": page, "page_size": page_size},
        headers=_get_headers(),
        timeout=10.0,
    )
    return _handle_response(resp)


def get_document_status(document_id: str) -> Dict[str, Any]:
    resp = httpx.get(f"{API_BASE}/documents/{document_id}/status", headers=_get_headers(), timeout=10.0)
    return _handle_response(resp)


def delete_document(document_id: str) -> None:
    resp = httpx.delete(f"{API_BASE}/documents/{document_id}", headers=_get_headers(), timeout=10.0)
    if resp.status_code != 204:
        _handle_response(resp)


# ── Queries ──────────────────────────────────────────────────────────────

def submit_query(
    question: str,
    document_ids: Optional[List[str]] = None,
    top_k: int = 5,
    enable_reranking: bool = True,
    enable_verification: bool = True,
) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "question": question,
        "options": {
            "top_k": top_k,
            "enable_reranking": enable_reranking,
            "enable_verification": enable_verification,
        },
    }
    if document_ids:
        payload["filters"] = {"document_ids": document_ids}
    resp = httpx.post(f"{API_BASE}/queries", json=payload, headers=_get_headers(), timeout=300.0)
    return _handle_response(resp)


def get_query_history(page: int = 1) -> Dict[str, Any]:
    resp = httpx.get(
        f"{API_BASE}/queries",
        params={"page": page, "page_size": 20},
        headers=_get_headers(),
        timeout=10.0,
    )
    return _handle_response(resp)


def delete_query(query_id: str) -> None:
    resp = httpx.delete(f"{API_BASE}/queries/{query_id}", headers=_get_headers(), timeout=10.0)
    if resp.status_code != 204:
        _handle_response(resp)


def submit_feedback(query_id: str, is_positive: bool, comment: str = "") -> Dict[str, Any]:
    resp = httpx.post(
        f"{API_BASE}/queries/{query_id}/feedback",
        json={"is_positive": is_positive, "comment": comment},
        headers=_get_headers(),
        timeout=10.0,
    )
    return _handle_response(resp)


# ── Reports ──────────────────────────────────────────────────────────────

def generate_report(
    title: Optional[str] = None,
    report_type: str = "compliance_summary",
    file_format: str = "pdf",
) -> Dict[str, Any]:
    payload: Dict[str, Any] = {"report_type": report_type, "file_format": file_format}
    if title and title.strip():
        payload["title"] = title.strip()

    resp = httpx.post(
        f"{API_BASE}/reports",
        json=payload,
        headers=_get_headers(),
        timeout=60.0,
    )
    return _handle_response(resp)


def list_reports(page: int = 1) -> Dict[str, Any]:
    resp = httpx.get(
        f"{API_BASE}/reports",
        params={"page": page},
        headers=_get_headers(),
        timeout=10.0,
    )
    return _handle_response(resp)


def delete_report(report_id: str) -> None:
    resp = httpx.delete(f"{API_BASE}/reports/{report_id}", headers=_get_headers(), timeout=10.0)
    if resp.status_code != 204:
        _handle_response(resp)


# ── Admin ────────────────────────────────────────────────────────────────

def get_analytics() -> Dict[str, Any]:
    resp = httpx.get(f"{API_BASE}/admin/analytics", headers=_get_headers(), timeout=10.0)
    return _handle_response(resp)


def get_audit_logs(page: int = 1) -> Dict[str, Any]:
    resp = httpx.get(
        f"{API_BASE}/admin/audit-logs",
        params={"page": page},
        headers=_get_headers(),
        timeout=10.0,
    )
    return _handle_response(resp)


# ── Health ───────────────────────────────────────────────────────────────

def health_check() -> Dict[str, Any]:
    resp = httpx.get(f"{API_BASE}/health", timeout=5.0)
    return resp.json()
