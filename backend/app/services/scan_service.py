"""
services/scan_service.py — Core scan execution logic, decoupled from HTTP.
Used by both the API endpoint and the scheduler.
"""
import json
import logging
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.oauth import decrypt_value
from app.connectors.servicenow import ServiceNowClient
from app.db.rule_loader import RuleLoader
from app.models.connection import SNConnection, ConnectionStatus
from app.models.scan_result import ScanResult
from app.analyzers.workflows import WorkflowAnalyzer
from app.analyzers.business_rules import BusinessRuleAnalyzer
from app.analyzers.extended import (
    ScriptIncludeAnalyzer, ScheduledJobAnalyzer, UIActionAnalyzer,
    DataPolicyAnalyzer, CatalogAnalyzer, KnowledgeAnalyzer,
    VirtualAgentAnalyzer, CMDBAnalyzer, FlowAnalyzer, IntegrationAnalyzer,
    ScopedAppAnalyzer, ACLAnalyzer, UpdateSetAnalyzer, ClientScriptAnalyzer,
)
from app.analyzers.base import Finding

logger = logging.getLogger("prism.scan_service")

ANALYZER_REGISTRY = [
    WorkflowAnalyzer, BusinessRuleAnalyzer,
    ScriptIncludeAnalyzer, ScheduledJobAnalyzer, UIActionAnalyzer,
    DataPolicyAnalyzer, CatalogAnalyzer, KnowledgeAnalyzer,
    VirtualAgentAnalyzer, CMDBAnalyzer, FlowAnalyzer, IntegrationAnalyzer,
    ScopedAppAnalyzer, ACLAnalyzer, UpdateSetAnalyzer, ClientScriptAnalyzer,
]


class ScanError(Exception):
    pass


async def execute_scan(conn: SNConnection, db: AsyncSession) -> ScanResult:
    """
    Run all analyzers against a connection. Persists and returns the ScanResult.
    Raises ScanError on unrecoverable failures.
    """
    if conn.status == ConnectionStatus.REVOKED:
        raise ScanError("Connection is revoked")

    try:
        client = ServiceNowClient.from_connection(conn, decrypt_value)
    except Exception as e:
        raise ScanError(f"Failed to build client: {e}")

    logger.info("Scan started: %s (%s)", conn.instance_url, conn.label)
    effective_rules = await RuleLoader(db).load(connection_id=conn.id)

    all_findings: list[Finding] = []
    for AnalyzerClass in ANALYZER_REGISTRY:
        try:
            analyzer = AnalyzerClass(client, rules=effective_rules.get(AnalyzerClass.name))
            findings = await analyzer.run()
            all_findings.extend(findings)
            logger.info("  %s: %d findings", AnalyzerClass.name, len(findings))
        except Exception as e:
            logger.error("  %s failed: %s", AnalyzerClass.name, str(e))

    # Two-tier: severity stats and total_findings count only customer-origin findings.
    # Platform-baseline findings are stored in findings_json but excluded from stats.
    customer_findings = [f for f in all_findings if f.origin == "customer"]
    severity_counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    for f in customer_findings:
        if f.severity.value in severity_counts:
            severity_counts[f.severity.value] += 1

    result = ScanResult(
        connection_id=conn.id,
        instance_url=conn.instance_url,
        label=conn.label,
        findings_json=json.dumps([f.model_dump(mode="json") for f in all_findings]),
        total_findings=len(customer_findings),
        **severity_counts,
    )
    db.add(result)
    conn.last_used_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(result)
    logger.info("Scan complete: %d findings", len(all_findings))
    return result
