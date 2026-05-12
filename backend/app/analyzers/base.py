"""
analyzers/base.py — Base class all analyzers inherit from.
Enforces consistent structure: run() → list of Finding objects.
"""
import json
from abc import ABC, abstractmethod
from enum import Enum
from datetime import datetime, timezone
from pathlib import Path
from pydantic import BaseModel, Field
from app.connectors.servicenow import ServiceNowClient

_RULES_DIR = Path(__file__).parent / "rules"


class Severity(str, Enum):
    CRITICAL = "critical"   # Blocks AI features entirely
    HIGH = "high"           # Significantly degrades AI quality
    MEDIUM = "medium"       # Workaround exists but painful
    LOW = "low"             # Minor, monitor over time
    INFO = "info"           # Context only


class Finding(BaseModel):
    analyzer: str
    title: str
    severity: Severity
    description: str
    origin: str = Field(default="customer")   # "customer" | "platform"
    affected_records: list[str] = Field(default_factory=list)
    remediation: str = ""
    fix_steps: list[str] = Field(default_factory=list)
    reference_url: str | None = None
    ai_products_blocked: list[str] = Field(default_factory=list)
    count: int = 0
    metadata: dict = Field(default_factory=dict)
    detected_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class BaseAnalyzer(ABC):
    name: str = "base"
    rules_file: str | None = None

    def __init__(self, client: ServiceNowClient, rules: dict | None = None):
        self.client = client
        self.findings: list[Finding] = []
        # rules from DB take precedence; fall back to bundled JSON for local dev / testing
        self.config: dict = rules if rules is not None else self._load_config()
        self.description: str = self.config.get("description", "")

    def _load_config(self) -> dict:
        if not self.rules_file:
            return {}
        path = _RULES_DIR / self.rules_file
        return json.loads(path.read_text()) if path.exists() else {}

    @abstractmethod
    async def run(self) -> list[Finding]:
        """Execute analysis. Returns list of findings."""
        ...

    def add_finding(self, **kwargs) -> Finding:
        f = Finding(analyzer=self.name, **kwargs)
        self.findings.append(f)
        return f

    _SEVERITY_DOWN: dict[Severity, Severity] = {
        Severity.CRITICAL: Severity.HIGH,
        Severity.HIGH:     Severity.MEDIUM,
        Severity.MEDIUM:   Severity.LOW,
        Severity.LOW:      Severity.INFO,
        Severity.INFO:     Severity.INFO,
    }

    def _downgrade_severity(self, sev: Severity) -> Severity:
        """Drop one severity level — used for platform-baseline findings."""
        return self._SEVERITY_DOWN[sev]

    def add_platform_finding(self, cfg: dict, customer_sev: Severity, platform_count: int) -> Finding | None:
        """Emit a single informational finding for OOB/platform records.

        Severity is one level below the customer finding.
        No per-record list — just the count and a note that this is platform baseline.
        Returns None (and emits nothing) when platform_count == 0.
        """
        if platform_count == 0:
            return None
        sev = self._downgrade_severity(customer_sev)
        base_title = cfg["title"].format(count=platform_count, threshold=platform_count)
        title = f"[Platform Baseline] {base_title}"
        description = (
            f"{cfg.get('description', '')}\n\n"
            f"**Note:** {platform_count} additional matching record(s) exist in "
            f"OOB/platform scope. These are shipped by ServiceNow and are informational only — "
            f"no action required unless your organization has modified them."
        ).strip()
        f = Finding(
            analyzer=self.name,
            title=title,
            severity=sev,
            origin="platform",
            description=description,
            count=platform_count,
        )
        self.findings.append(f)
        return f

    def _build_query(self, cfg: dict) -> str:
        """Build the SN sysparm_query string, appending customer scope filter when configured.

        Set customer_scope_filter=true in the check config to restrict results to
        customer-created/modified records only (excludes OOB platform content).

        Override the filter field/value for tables that use a different scoping column:
          scope_filter_field  — default: sys_customer_update
          scope_filter_value  — default: true
        Example for sys_scope table:
          scope_filter_field=source, scope_filter_value=customer
        """
        query = cfg["query"]
        if cfg.get("customer_scope_filter", False):
            field = cfg.get("scope_filter_field", "sys_customer_update")
            value = cfg.get("scope_filter_value", "true")
            query = f"{query}^{field}={value}"
        return query

