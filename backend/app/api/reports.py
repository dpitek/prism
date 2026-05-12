"""
api/reports.py — Retrieve persisted scan results, trends, and export formats.
"""
import json
import logging
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_api_key
from app.db.database import get_db
from app.models.scan_result import ScanResult
from app.models.note import Note
from app.analyzers.base import Finding, Severity

logger = logging.getLogger("prism.reports")
router = APIRouter(dependencies=[Depends(require_api_key)])

_SEVERITY_ORDER = [Severity.CRITICAL, Severity.HIGH, Severity.MEDIUM, Severity.LOW, Severity.INFO]


class ReportResponse(BaseModel):
    scan_id: str
    connection_id: str
    instance_url: str
    label: str
    total_findings: int
    critical: int
    high: int
    medium: int
    low: int
    findings: list[Finding]
    created_at: str


class TrendPoint(BaseModel):
    date: str
    critical: int
    high: int
    medium: int
    low: int
    total: int


def _render_finding_block(
    lines: list[str],
    idx: int,
    f: Finding,
    finding_notes_map: dict,
) -> None:
    """Append a single finding block to `lines` in place."""
    lines += [f"#### {f.title}", ""]
    lines.append(f.description)
    lines.append("")
    if f.remediation:
        lines += [f"**Remediation:** {f.remediation}", ""]
    if f.fix_steps:
        lines.append("**Fix Steps:**")
        lines += [f"{i+1}. {step}" for i, step in enumerate(f.fix_steps)]
        lines.append("")
    if f.reference_url:
        lines += [f"**Reference:** {f.reference_url}", ""]
    if f.ai_products_blocked:
        lines += [f"**AI Products Blocked:** {', '.join(f.ai_products_blocked)}", ""]
    if f.affected_records:
        preview = f.affected_records[:10]
        lines.append(f"**Affected Records ({f.count}):**")
        lines += [f"- `{r}`" for r in preview]
        if f.count > len(preview):
            lines.append(f"- *+{f.count - len(preview)} more*")
        lines.append("")
    for n in finding_notes_map.get(idx, []):
        ts = n.created_at.strftime("%Y-%m-%d %H:%M UTC")
        edit_tag = f" *(edited, v{n.version})*" if n.version > 1 else ""
        lines.append(f"> 📝 **{n.author}** — {ts}{edit_tag}")
        lines.append(f"> {n.content}")
        lines.append("")


def _render_markdown(result: ScanResult, findings: list[Finding], notes: list[Note] | None = None) -> str:
    customer = [f for f in findings if f.origin == "customer"]
    platform = [f for f in findings if f.origin == "platform"]

    platform_total = sum(f.count for f in platform)

    lines = [
        "# Prism — Platform Analysis Report",
        "",
        f"**Instance:** {result.instance_url}  ",
        f"**Label:** {result.label}  ",
        f"**Scan ID:** `{result.id}`  ",
        f"**Date:** {result.created_at.strftime('%Y-%m-%d %H:%M UTC')}",
        "",
        "## Summary",
        "",
        "> Stats reflect **customer customizations only**. Platform baseline findings are listed separately.",
        "",
        "| Severity | Count |",
        "|---|---|",
        f"| Critical | {result.critical} |",
        f"| High | {result.high} |",
        f"| Medium | {result.medium} |",
        f"| Low | {result.low} |",
        f"| **Total (Customer)** | **{result.total_findings}** |",
    ]
    if platform_total > 0:
        lines.append(f"| Platform Baseline | {platform_total} (informational) |")

    # Scan-level notes
    scan_notes = [n for n in (notes or []) if n.note_type == "scan"]
    if scan_notes:
        lines += ["", "## Analyst Notes", ""]
        for n in scan_notes:
            ts = n.created_at.strftime("%Y-%m-%d %H:%M UTC")
            edit_tag = f" *(edited, v{n.version})*" if n.version > 1 else ""
            lines.append(f"> **{n.author}** — {ts}{edit_tag}")
            lines.append(f"> {n.content}")
            lines.append("")

    # Finding-level notes map (index-based, customer findings only)
    finding_notes_map: dict[int, list[Note]] = {}
    for n in (notes or []):
        if n.note_type == "finding" and n.finding_index is not None:
            finding_notes_map.setdefault(n.finding_index, []).append(n)

    # ── Customer Findings ──────────────────────────────────────────────────────
    lines += ["", "## Customer Findings", ""]
    if customer:
        grouped: dict[Severity, list[tuple[int, Finding]]] = {}
        for i, f in enumerate(findings):
            if f.origin == "customer":
                grouped.setdefault(f.severity, []).append((i, f))

        for sev in _SEVERITY_ORDER:
            if sev not in grouped:
                continue
            lines += [f"### {sev.value.upper()}", ""]
            for idx, f in grouped[sev]:
                _render_finding_block(lines, idx, f, finding_notes_map)
    else:
        lines += ["> No customer-origin findings detected.", ""]

    # ── Platform Baseline ──────────────────────────────────────────────────────
    if platform:
        lines += ["", "## Platform Baseline", ""]
        lines += [
            "> These findings exist in OOB ServiceNow content. "
            "They are **informational only** — no action required unless your org has modified them.",
            "",
        ]
        grouped_p: dict[Severity, list[Finding]] = {}
        for f in platform:
            grouped_p.setdefault(f.severity, []).append(f)

        for sev in _SEVERITY_ORDER:
            if sev not in grouped_p:
                continue
            lines += [f"### {sev.value.upper()}", ""]
            for f in grouped_p[sev]:
                lines += [f"#### {f.title}", ""]
                lines.append(f.description)
                lines.append("")

    return "\n".join(lines)


@router.get("/trends", response_model=list[TrendPoint])
async def get_trends(
    connection_id: str | None = Query(None),
    days: int = Query(30, ge=7, le=365),
    db: AsyncSession = Depends(get_db),
):
    """Time-series severity counts, grouped by day, for the last N days."""
    since = datetime.now(timezone.utc) - timedelta(days=days)

    q = select(
        func.date(ScanResult.created_at).label("date"),
        func.sum(ScanResult.critical).label("critical"),
        func.sum(ScanResult.high).label("high"),
        func.sum(ScanResult.medium).label("medium"),
        func.sum(ScanResult.low).label("low"),
        func.sum(ScanResult.total_findings).label("total"),
    ).where(ScanResult.created_at >= since)

    if connection_id:
        q = q.where(ScanResult.connection_id == connection_id)

    q = q.group_by(func.date(ScanResult.created_at)).order_by(func.date(ScanResult.created_at))
    rows = (await db.execute(q)).all()

    return [
        TrendPoint(
            date=str(row.date),
            critical=int(row.critical or 0),
            high=int(row.high or 0),
            medium=int(row.medium or 0),
            low=int(row.low or 0),
            total=int(row.total or 0),
        )
        for row in rows
    ]


@router.get("/{scan_id}", response_model=ReportResponse)
async def get_report(scan_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.get(ScanResult, scan_id)
    if not result:
        raise HTTPException(status_code=404, detail="Scan not found")
    findings = [Finding(**f) for f in json.loads(result.findings_json)]
    return ReportResponse(
        scan_id=result.id,
        connection_id=result.connection_id,
        instance_url=result.instance_url,
        label=result.label,
        total_findings=result.total_findings,
        critical=result.critical,
        high=result.high,
        medium=result.medium,
        low=result.low,
        findings=findings,
        created_at=result.created_at.isoformat(),
    )


@router.get("/{scan_id}/markdown", response_class=PlainTextResponse)
async def get_report_markdown(scan_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.get(ScanResult, scan_id)
    if not result:
        raise HTTPException(status_code=404, detail="Scan not found")
    findings = [Finding(**f) for f in json.loads(result.findings_json)]
    scan_notes = (
        await db.execute(
            select(Note)
            .where(Note.scan_id == scan_id, Note.is_current == True)
            .order_by(Note.note_type, Note.finding_index.asc().nulls_first(), Note.created_at)
        )
    ).scalars().all()
    return _render_markdown(result, findings, list(scan_notes))


@router.get("/", response_model=list[dict])
async def list_reports(connection_id: str | None = None, db: AsyncSession = Depends(get_db)):
    q = select(
        ScanResult.id,
        ScanResult.connection_id,
        ScanResult.instance_url,
        ScanResult.label,
        ScanResult.total_findings,
        ScanResult.critical,
        ScanResult.high,
        ScanResult.medium,
        ScanResult.low,
        ScanResult.created_at,
    ).order_by(ScanResult.created_at.desc())

    if connection_id:
        q = q.where(ScanResult.connection_id == connection_id)

    rows = await db.execute(q)
    return [row._asdict() for row in rows]
