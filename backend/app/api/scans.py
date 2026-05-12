"""
api/scans.py — Scan orchestration endpoint.
Core logic lives in services/scan_service.py (shared with scheduler).
"""
import logging
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_api_key
from app.db.database import get_db
from app.models.connection import SNConnection
from app.services.scan_service import execute_scan, ScanError, ANALYZER_REGISTRY
from app.analyzers.base import Finding

logger = logging.getLogger("prism.scans")
router = APIRouter(dependencies=[Depends(require_api_key)])


class ScanRequest(BaseModel):
    connection_id: str


class ScanResponse(BaseModel):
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


@router.post("/", response_model=ScanResponse, status_code=201)
async def run_scan(req: ScanRequest, db: AsyncSession = Depends(get_db)):
    conn = await db.get(SNConnection, req.connection_id)
    if not conn:
        raise HTTPException(status_code=404, detail="Connection not found")

    try:
        result = await execute_scan(conn, db)
    except ScanError as e:
        raise HTTPException(status_code=400, detail=str(e))

    import json
    findings = [Finding(**f) for f in json.loads(result.findings_json)]
    return ScanResponse(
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
    )
