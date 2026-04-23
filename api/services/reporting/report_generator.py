"""Report generator — create compliance reports from query history and analysis."""

from __future__ import annotations

import textwrap
import unicodedata
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import fitz
from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api.core.config import get_settings
from api.models.query import Query
from api.models.report import Report
from api.utils.s3_client import upload_file

settings = get_settings()


async def gather_report_data(
    db: AsyncSession,
    tenant_id: str,
    report_type: str,
    config: Dict[str, Any],
) -> Dict[str, Any]:
    """Gather data for the report based on type and config."""
    data: Dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "report_type": report_type,
        "tenant_id": tenant_id,
    }

    # Fetch recent queries
    stmt = (
        select(Query)
        .where(Query.tenant_id == tenant_id)
        .order_by(Query.created_at.desc())
        .limit(config.get("max_queries", 50))
    )
    result = await db.execute(stmt)
    queries = result.scalars().all()

    data["queries"] = [
        {
            "question": q.question,
            "answer": q.answer[:500] if q.answer else "",
            "confidence_score": q.confidence_score,
            "created_at": q.created_at.isoformat() if q.created_at else None,
        }
        for q in queries
    ]

    # Compute summary stats
    scores = [q.confidence_score for q in queries if q.confidence_score is not None]
    data["summary"] = {
        "total_queries": len(queries),
        "avg_confidence": round(sum(scores) / len(scores), 3) if scores else 0.0,
        "high_confidence_count": sum(1 for s in scores if s >= 0.8),
        "low_confidence_count": sum(1 for s in scores if s < 0.5),
    }

    return data


def render_report_text(data: Dict[str, Any]) -> str:
    """Render report as plain text."""
    lines = [
        "=" * 60,
        "HEALTHCARE COMPLIANCE ANALYSIS REPORT",
        "=" * 60,
        f"Generated: {data['generated_at']}",
        f"Report Type: {data['report_type']}",
        "",
        "-" * 40,
        "SUMMARY",
        "-" * 40,
    ]

    summary = data.get("summary", {})
    lines.append(f"Total Queries Analyzed: {summary.get('total_queries', 0)}")
    lines.append(f"Average Confidence: {summary.get('avg_confidence', 0):.1%}")
    lines.append(f"High Confidence (>=80%): {summary.get('high_confidence_count', 0)}")
    lines.append(f"Low Confidence (<50%): {summary.get('low_confidence_count', 0)}")
    lines.append("")

    lines.append("-" * 40)
    lines.append("QUERY DETAILS")
    lines.append("-" * 40)

    queries = data.get("queries", [])
    if not queries:
        lines.append("No completed queries are available yet for this report.")
    else:
        for i, q in enumerate(queries, 1):
            lines.append(f"\n{i}. Q: {q['question']}")
            lines.append(f"   Confidence: {q.get('confidence_score', 0):.1%}")
            lines.append(f"   A: {q['answer'][:200]}...")

    lines.append("\n" + "=" * 60)
    lines.append("END OF REPORT")
    return "\n".join(lines)


def _normalize_file_format(file_format: str) -> str:
    normalized = (file_format or "pdf").strip().lower()
    if normalized not in {"pdf", "txt"}:
        return "pdf"
    return normalized


def _pdf_safe_text(value: str) -> str:
    return unicodedata.normalize("NFKD", value).encode("ascii", "replace").decode("ascii")


def _wrap_pdf_lines(text: str, width: int = 96) -> List[str]:
    wrapped: List[str] = []
    for raw_line in text.splitlines():
        safe_line = _pdf_safe_text(raw_line.rstrip())
        if not safe_line:
            wrapped.append("")
            continue

        wrapped.extend(
            textwrap.wrap(
                safe_line,
                width=width,
                break_long_words=False,
                break_on_hyphens=False,
            )
            or [""]
        )

    return wrapped or [""]


def _format_pdf_title(title: str) -> str:
    cleaned = " ".join((title or "").split()).strip()
    if not cleaned:
        return "Compliance Report"
    return cleaned.title() if cleaned.lower() == cleaned else cleaned


def _format_pdf_timestamp(timestamp: Optional[str]) -> str:
    if not timestamp:
        return "Unknown"
    return timestamp.replace("T", " ").split("+")[0].split(".")[0]


def _format_report_type_label(report_type: Optional[str]) -> str:
    normalized = " ".join((report_type or "compliance_summary").replace("_", " ").split())
    return normalized.title()


def _add_pdf_page(
    document: fitz.Document,
    *,
    title_text: str,
    subtitle_text: str,
    page_width: float,
    page_height: float,
    margin_x: float,
    header_y: float,
    separator_y: float,
) -> tuple[fitz.Page, float]:
    page = document.new_page(width=page_width, height=page_height)

    title_width = fitz.get_text_length(title_text, fontname="helv", fontsize=19)
    subtitle_width = fitz.get_text_length(subtitle_text, fontname="helv", fontsize=9)
    page.insert_text(
        fitz.Point(max(margin_x, (page_width - title_width) / 2), header_y + 20),
        title_text,
        fontsize=19,
        fontname="helv",
        color=(0.12, 0.16, 0.22),
    )
    page.insert_text(
        fitz.Point(max(margin_x, (page_width - subtitle_width) / 2), header_y + 38),
        subtitle_text,
        fontsize=9,
        fontname="helv",
        color=(0.42, 0.46, 0.52),
    )
    page.draw_line(
        (margin_x, separator_y),
        (page_width - margin_x, separator_y),
        color=(0.84, 0.87, 0.91),
        width=1,
    )
    return page, separator_y + 18


def _draw_pdf_section_heading(
    page: fitz.Page,
    *,
    title: str,
    y: float,
    margin_x: float,
    page_width: float,
) -> float:
    page.insert_text(
        fitz.Point(margin_x, y),
        _pdf_safe_text(title),
        fontsize=13,
        fontname="helv",
        color=(0.19, 0.34, 0.58),
    )
    page.draw_line(
        (margin_x, y + 6),
        (page_width - margin_x, y + 6),
        color=(0.9, 0.92, 0.95),
        width=0.8,
    )
    return y + 18


def _draw_pdf_metric_card(
    page: fitz.Page,
    *,
    x: float,
    y: float,
    width: float,
    height: float,
    label: str,
    value: str,
    fill: tuple[float, float, float],
) -> None:
    rect = fitz.Rect(x, y, x + width, y + height)
    page.draw_rect(rect, color=(0.84, 0.88, 0.94), fill=fill, width=0.8)
    page.insert_text(
        fitz.Point(x + 12, y + 18),
        _pdf_safe_text(label),
        fontsize=8,
        fontname="helv",
        color=(0.41, 0.46, 0.53),
    )
    page.insert_text(
        fitz.Point(x + 12, y + 40),
        _pdf_safe_text(value),
        fontsize=16,
        fontname="helv",
        color=(0.12, 0.16, 0.22),
    )


def _estimate_query_block_height(question_lines: List[str], answer_lines: List[str]) -> float:
    return 78 + (len(question_lines) * 14) + (len(answer_lines) * 12.5)


def _draw_pdf_line_block(
    page: fitz.Page,
    *,
    lines: List[str],
    x: float,
    y: float,
    font_size: float,
    color: tuple[float, float, float],
    line_step: float,
) -> float:
    current_y = y
    for line in lines:
        page.insert_text(
            fitz.Point(x, current_y),
            line,
            fontsize=font_size,
            fontname="helv",
            color=color,
        )
        current_y += line_step
    return current_y


def _draw_pdf_centered_lines(
    page: fitz.Page,
    *,
    lines: List[str],
    y: float,
    page_width: float,
    font_size: float,
    color: tuple[float, float, float],
    line_step: float,
    margin_x: float,
) -> float:
    current_y = y
    for line in lines:
        line_width = fitz.get_text_length(line, fontname="helv", fontsize=font_size)
        x = max(margin_x, (page_width - line_width) / 2)
        page.insert_text(
            fitz.Point(x, current_y),
            line,
            fontsize=font_size,
            fontname="helv",
            color=color,
        )
        current_y += line_step
    return current_y


def _draw_pdf_query_block(
    page: fitz.Page,
    *,
    query_index: int,
    query: Dict[str, Any],
    y: float,
    margin_x: float,
    page_width: float,
) -> float:
    question_text = _pdf_safe_text(query.get("question", "Untitled question"))
    answer_text = " ".join((query.get("answer") or "No answer was stored for this query.").split())
    if len(answer_text) > 420:
        answer_text = f"{answer_text[:417].rstrip()}..."
    answer_text = _pdf_safe_text(answer_text)
    confidence_value = float(query.get("confidence_score", 0.0) or 0.0)
    created_at = _format_pdf_timestamp(query.get("created_at"))

    question_lines = _wrap_pdf_lines(f"Q: {question_text}", width=82)
    answer_lines = _wrap_pdf_lines(f"A: {answer_text}", width=86)
    block_height = _estimate_query_block_height(question_lines, answer_lines)
    rect = fitz.Rect(margin_x, y, page_width - margin_x, y + block_height)
    page.draw_rect(rect, color=(0.86, 0.89, 0.94), fill=(0.98, 0.985, 0.995), width=0.8)

    page.insert_text(
        fitz.Point(margin_x + 14, y + 18),
        f"Query {query_index}",
        fontsize=11,
        fontname="helv",
        color=(0.19, 0.34, 0.58),
    )

    metadata_text = f"Confidence: {confidence_value:.1%}    |    Created: {created_at}"
    page.insert_text(
        fitz.Point(margin_x + 14, y + 34),
        _pdf_safe_text(metadata_text),
        fontsize=8.5,
        fontname="helv",
        color=(0.41, 0.46, 0.53),
    )

    question_end_y = _draw_pdf_line_block(
        page,
        lines=question_lines,
        x=margin_x + 14,
        y=y + 52,
        font_size=10.6,
        color=(0.14, 0.17, 0.22),
        line_step=13.5,
    )
    _draw_pdf_line_block(
        page,
        lines=answer_lines,
        x=margin_x + 14,
        y=question_end_y + 4,
        font_size=9.6,
        color=(0.24, 0.27, 0.33),
        line_step=12.5,
    )
    return block_height


def render_report_pdf(title: str, data: Dict[str, Any]) -> bytes:
    """Render report as a structured PDF using PyMuPDF."""
    summary = data.get("summary", {})
    queries = data.get("queries", [])

    document = fitz.open()
    pretty_title = _format_pdf_title(title)
    document.set_metadata({"title": _pdf_safe_text(pretty_title)})

    page_rect = fitz.paper_rect("a4")
    page_width = page_rect.width
    page_height = page_rect.height
    margin_x = 42
    header_y = 34
    separator_y = header_y + 52
    footer_y = page_height - 30

    title_text = _pdf_safe_text(pretty_title)
    subtitle_text = "Healthcare Compliance Analyzer Report"
    page_numbers: List[int] = []

    page, current_y = _add_pdf_page(
        document,
        title_text=title_text,
        subtitle_text=subtitle_text,
        page_width=page_width,
        page_height=page_height,
        margin_x=margin_x,
        header_y=header_y,
        separator_y=separator_y,
    )
    page_numbers.append(page.number)

    generated_text = f"Generated: {_format_pdf_timestamp(data.get('generated_at'))}"
    report_type_text = f"Report Type: {_format_report_type_label(data.get('report_type'))}"
    report_type_width = fitz.get_text_length(report_type_text, fontname="helv", fontsize=8.5)
    page.insert_text(
        fitz.Point(margin_x, current_y),
        _pdf_safe_text(generated_text),
        fontsize=8.5,
        fontname="helv",
        color=(0.41, 0.46, 0.53),
    )
    page.insert_text(
        fitz.Point(page_width - margin_x - report_type_width, current_y),
        _pdf_safe_text(report_type_text),
        fontsize=8.5,
        fontname="helv",
        color=(0.41, 0.46, 0.53),
    )
    current_y += 24

    current_y = _draw_pdf_section_heading(
        page,
        title="Executive Summary",
        y=current_y,
        margin_x=margin_x,
        page_width=page_width,
    )

    card_gap = 12
    card_width = (page_width - (margin_x * 2) - card_gap) / 2
    card_height = 54
    metric_cards = [
        ("Total Queries", str(summary.get("total_queries", 0)), (0.95, 0.98, 1.0)),
        ("Average Confidence", f"{summary.get('avg_confidence', 0):.1%}", (0.95, 0.99, 0.97)),
        ("High Confidence", str(summary.get("high_confidence_count", 0)), (1.0, 0.98, 0.94)),
        ("Low Confidence", str(summary.get("low_confidence_count", 0)), (1.0, 0.96, 0.96)),
    ]

    for idx, (label, value, fill) in enumerate(metric_cards):
        row = idx // 2
        col = idx % 2
        x = margin_x + col * (card_width + card_gap)
        y = current_y + row * (card_height + card_gap)
        _draw_pdf_metric_card(page, x=x, y=y, width=card_width, height=card_height, label=label, value=value, fill=fill)

    current_y += (card_height * 2) + card_gap + 18
    current_y = _draw_pdf_section_heading(
        page,
        title="Query Analysis",
        y=current_y,
        margin_x=margin_x,
        page_width=page_width,
    )

    if not queries:
        note_rect = fitz.Rect(margin_x, current_y, page_width - margin_x, current_y + 72)
        page.draw_rect(note_rect, color=(0.86, 0.89, 0.94), fill=(0.98, 0.985, 0.995), width=0.8)
        _draw_pdf_centered_lines(
            page,
            lines=_wrap_pdf_lines("No completed queries are available yet for this report.", width=48),
            y=current_y + 30,
            page_width=page_width,
            font_size=10.5,
            color=(0.24, 0.27, 0.33),
            line_step=13,
            margin_x=margin_x + 14,
        )
    else:
        for query_index, query in enumerate(queries, 1):
            question_lines = _wrap_pdf_lines(f"Q: {_pdf_safe_text(query.get('question', 'Untitled question'))}", width=82)
            answer_text = " ".join((query.get("answer") or "No answer was stored for this query.").split())
            if len(answer_text) > 420:
                answer_text = f"{answer_text[:417].rstrip()}..."
            answer_lines = _wrap_pdf_lines(f"A: {_pdf_safe_text(answer_text)}", width=86)
            block_height = _estimate_query_block_height(question_lines, answer_lines)

            if current_y + block_height > footer_y - 8:
                page, current_y = _add_pdf_page(
                    document,
                    title_text=title_text,
                    subtitle_text=subtitle_text,
                    page_width=page_width,
                    page_height=page_height,
                    margin_x=margin_x,
                    header_y=header_y,
                    separator_y=separator_y,
                )
                page_numbers.append(page.number)
                current_y = _draw_pdf_section_heading(
                    page,
                    title="Query Analysis (Continued)",
                    y=current_y,
                    margin_x=margin_x,
                    page_width=page_width,
                )

            drawn_height = _draw_pdf_query_block(
                page,
                query_index=query_index,
                query=query,
                y=current_y,
                margin_x=margin_x,
                page_width=page_width,
            )
            current_y += drawn_height + 12

    total_pages = len(page_numbers)
    for page_index, page_number in enumerate(page_numbers, 1):
        page = document.load_page(page_number)
        footer_text = f"{page_index}/{total_pages}"
        footer_width = fitz.get_text_length(footer_text, fontname="helv", fontsize=9)
        page.insert_text(
            fitz.Point(max(margin_x, (page_width - footer_width) / 2), footer_y),
            footer_text,
            fontsize=9,
            fontname="helv",
            color=(0.45, 0.45, 0.45),
        )

    try:
        return document.write()
    finally:
        document.close()


def render_report_output(
    title: str,
    data: Dict[str, Any],
    file_format: str,
) -> tuple[bytes, str, str, str]:
    actual_file_format = _normalize_file_format(file_format)
    if actual_file_format == "pdf":
        return render_report_pdf(title, data), "application/pdf", "pdf", actual_file_format

    content_text = render_report_text(data)
    return content_text.encode("utf-8"), "text/plain; charset=utf-8", "txt", actual_file_format


async def generate_report(
    db: AsyncSession,
    tenant_id: str,
    user_id: str,
    title: str,
    report_type: str = "compliance_summary",
    file_format: str = "pdf",
    config: Optional[Dict[str, Any]] = None,
) -> Report:
    """Generate and store a compliance report."""
    config = dict(config or {})

    # Gather data
    data = await gather_report_data(db, tenant_id, report_type, config)

    content_bytes, content_type, extension, actual_file_format = render_report_output(
        title=title,
        data=data,
        file_format=file_format,
    )
    if file_format and file_format != actual_file_format:
        config["requested_file_format"] = file_format

    # Upload to S3
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    s3_key = f"reports/{tenant_id}/{timestamp}_{title.replace(' ', '_')}.{extension}"

    await upload_file(
        content_bytes,
        s3_key,
        content_type=content_type,
        bucket=settings.MINIO_BUCKET_REPORTS,
    )

    # Create DB record
    report = Report(
        tenant_id=tenant_id,
        generated_by=user_id,
        title=title,
        report_type=report_type,
        s3_key=s3_key,
        file_format=actual_file_format,
        status="READY",
        config=config,
    )
    db.add(report)
    await db.flush()

    logger.info(f"Report generated: {report.id} ({s3_key})")
    return report
